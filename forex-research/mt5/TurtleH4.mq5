//+------------------------------------------------------------------+
//| TurtleH4.mq5                                                     |
//| Stratégie Turtle complète sur bougies H4 (PROTOCOL.md, version 7)|
//|                                                                  |
//| Système 1 : cassure du canal 20, sortie canal 10, ignorée si la  |
//|             cassure précédente était gagnante.                   |
//| Système 2 : cassure du canal 55, sortie canal 20.                |
//| Stop 2 N depuis la dernière entrée, jusqu'à 4 unités, une de plus|
//| tous les 0,5 N. N = ATR de Wilder sur 20 bougies H4.             |
//|                                                                  |
//| À utiliser d'abord sur un compte de démonstration.               |
//+------------------------------------------------------------------+
#property version   "1.11"
#property strict

#include <Trade/Trade.mqh>

input double RiskPercentPerUnit = 0.5;      // Risque par unité, en % du capital
input int    Entry1             = 20;       // Système 1 : canal d'entrée (bougies H4)
input int    Exit1              = 10;       // Système 1 : canal de sortie
input int    Entry2             = 55;       // Système 2 : canal d'entrée
input int    Exit2              = 20;       // Système 2 : canal de sortie
input int    AtrPeriod          = 20;       // Période de N (ATR de Wilder)
input double StopN              = 2.0;      // Stop, en N depuis la dernière entrée
input double AddN               = 0.5;      // Renforcement tous les x N
input int    MaxUnits           = 4;        // Nombre maximal d'unités
input bool   AllowLong          = true;     // Autoriser les achats
input bool   AllowShort         = true;     // Autoriser les ventes
input double SpreadMultipleMax  = 5.0;      // Entrée refusée si spread > x fois le spread habituel (0 = désactivé)
input int    MaxSpreadPoints    = 0;        // Plafond fixe du spread, en points (0 = sans limite)
input int    SlippagePoints     = 50;       // Écart d'exécution toléré, en points
input long   Magic              = 20261217; // Identifiant des ordres de ce programme

CTrade   trade;

// Position réelle
int      rSide = 0, rSys = 0, rUnits = 0;
double   rN = 0, rStop = 0, rNext = 0, rLots = 0;
// Suivi virtuel du système 1 (une unité, prise ou non)
int      vSide = 0, vLastWin = -1;          // vLastWin : -1 inconnu, 0 perdante, 1 gagnante
double   vEntry = 0, vStop = 0;
datetime lastCloseBar = 0;
int      pendS1 = 0;                        // signal système 1 en attente d'un spread normal
// Spread habituel du courtier, mesuré en continu (une mesure par minute, moyenne sur environ un jour)
double   sprAvg = 0;
int      sprCount = 0;
datetime sprBar = 0;
// Niveaux calculés sur les bougies H4 closes
datetime levelsBar = 0;
bool     levelsOk = false;
double   U1, L1, U2, L2, XU1, XL1, XU2, XL2, Ncur;

//--- état conservé entre deux redémarrages --------------------------------
string Key(const string name)
  {
   return StringFormat("TurtleH4_%s_%I64d_%s", _Symbol, Magic, name);
  }

void SaveState()
  {
   GlobalVariableSet(Key("rSide"), rSide);
   GlobalVariableSet(Key("rSys"), rSys);
   GlobalVariableSet(Key("rUnits"), rUnits);
   GlobalVariableSet(Key("rN"), rN);
   GlobalVariableSet(Key("rStop"), rStop);
   GlobalVariableSet(Key("rNext"), rNext);
   GlobalVariableSet(Key("rLots"), rLots);
   GlobalVariableSet(Key("vSide"), vSide);
   GlobalVariableSet(Key("vLastWin"), vLastWin);
   GlobalVariableSet(Key("vEntry"), vEntry);
   GlobalVariableSet(Key("vStop"), vStop);
   GlobalVariableSet(Key("lastCloseBar"), (double)lastCloseBar);
   GlobalVariableSet(Key("pendS1"), pendS1);
   GlobalVariableSet(Key("sprAvg"), sprAvg);
   GlobalVariableSet(Key("sprCount"), sprCount);
  }

double Load(const string name, const double fallback)
  {
   string k = Key(name);
   return GlobalVariableCheck(k) ? GlobalVariableGet(k) : fallback;
  }

void LoadState()
  {
   rSide  = (int)Load("rSide", 0);
   rSys   = (int)Load("rSys", 0);
   rUnits = (int)Load("rUnits", 0);
   rN     = Load("rN", 0);
   rStop  = Load("rStop", 0);
   rNext  = Load("rNext", 0);
   rLots  = Load("rLots", 0);
   vSide    = (int)Load("vSide", 0);
   vLastWin = (int)Load("vLastWin", -1);
   vEntry   = Load("vEntry", 0);
   vStop    = Load("vStop", 0);
   lastCloseBar = (datetime)Load("lastCloseBar", 0);
   pendS1   = (int)Load("pendS1", 0);
   sprAvg   = Load("sprAvg", 0);
   sprCount = (int)Load("sprCount", 0);
  }

//--- positions de ce programme sur ce symbole -----------------------------
int CountPositions()
  {
   int n = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong ticket = PositionGetTicket(i);
      if(ticket == 0)
         continue;
      if(PositionGetString(POSITION_SYMBOL) == _Symbol && PositionGetInteger(POSITION_MAGIC) == Magic)
         n++;
     }
   return n;
  }

bool CloseAll()
  {
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong ticket = PositionGetTicket(i);
      if(ticket == 0)
         continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol || PositionGetInteger(POSITION_MAGIC) != Magic)
         continue;
      if(!trade.PositionClose(ticket))
         Print("Clôture refusée, ticket ", ticket, " : ", trade.ResultRetcodeDescription());
     }
   return CountPositions() == 0;
  }

void SetStops(const double sl)
  {
   double price = NormalizeDouble(sl, _Digits);
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong ticket = PositionGetTicket(i);
      if(ticket == 0)
         continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol || PositionGetInteger(POSITION_MAGIC) != Magic)
         continue;
      if(MathAbs(PositionGetDouble(POSITION_SL) - price) < _Point / 2)
         continue;
      if(!trade.PositionModify(ticket, price, 0))
         Print("Stop non modifié, ticket ", ticket, " : ", trade.ResultRetcodeDescription());
     }
  }

//--- taille d'une unité : RiskPercentPerUnit % du capital perdu à StopN x N
double CalcLots(const double n)
  {
   double tickSize  = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   double tickValue = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double step      = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double minLot    = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double maxLot    = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   if(tickSize <= 0 || tickValue <= 0 || step <= 0 || n <= 0)
      return 0;
   double riskMoney  = AccountInfoDouble(ACCOUNT_EQUITY) * RiskPercentPerUnit / 100.0;
   double lossPerLot = StopN * n / tickSize * tickValue;
   double lots = MathFloor(riskMoney / lossPerLot / step) * step;
   if(lots < minLot)
     {
      // Un seul message par bougie H4, pas un par tick.
      static datetime warned = 0;
      datetime bar = iTime(_Symbol, PERIOD_H4, 0);
      if(bar != warned)
        {
         warned = bar;
         Print("Entrée ignorée : la taille calculée (", DoubleToString(riskMoney / lossPerLot, 4),
               " lot) est sous le minimum du courtier (", minLot, "). Risque demandé : ",
               DoubleToString(riskMoney, 2), ", risque au lot minimum : ",
               DoubleToString(lossPerLot * minLot, 2), ".");
        }
      return 0;
     }
   return NormalizeDouble(MathMin(lots, maxLot), 8);
  }

//--- mesure le spread habituel : une valeur par minute, lissée sur 1 440 minutes
void TrackSpread(const double bid, const double ask, const datetime m1)
  {
   if(m1 == sprBar)
      return;
   sprBar = m1;
   double cur = (ask - bid) / _Point;
   sprCount++;
   if(sprCount == 1)
      sprAvg = cur;
   else
      sprAvg += (cur - sprAvg) / MathMin(sprCount, 1440);
   if(sprCount % 60 == 0)
     {
      GlobalVariableSet(Key("sprAvg"), sprAvg);
      GlobalVariableSet(Key("sprCount"), sprCount);
     }
  }

//--- le spread actuel est-il acceptable par rapport à l'habitude du courtier ?
bool SpreadOk()
  {
   double cur = (SymbolInfoDouble(_Symbol, SYMBOL_ASK) - SymbolInfoDouble(_Symbol, SYMBOL_BID)) / _Point;
   if(MaxSpreadPoints > 0 && cur > MaxSpreadPoints)
      return false;
   if(SpreadMultipleMax > 0 && sprCount >= 60 && sprAvg > 0 && cur > SpreadMultipleMax * sprAvg)
      return false;
   return true;
  }

//--- ouvre une unité au marché ; renvoie le prix d'exécution dans fill ----
bool OpenUnit(const int side, const double sl, double &fill)
  {
   double price = NormalizeDouble(sl, _Digits);
   bool sent = (side > 0) ? trade.Buy(rLots, _Symbol, 0, price, 0, "Turtle")
                          : trade.Sell(rLots, _Symbol, 0, price, 0, "Turtle");
   uint code = trade.ResultRetcode();
   if(!sent || (code != TRADE_RETCODE_DONE && code != TRADE_RETCODE_DONE_PARTIAL && code != TRADE_RETCODE_PLACED))
     {
      Print("Ordre refusé : ", trade.ResultRetcodeDescription());
      return false;
     }
   fill = trade.ResultPrice();
   if(fill <= 0)
      fill = (side > 0) ? SymbolInfoDouble(_Symbol, SYMBOL_ASK) : SymbolInfoDouble(_Symbol, SYMBOL_BID);
   return true;
  }

//--- canaux et N à partir des bougies H4 closes ---------------------------
bool UpdateLevels()
  {
   datetime t = iTime(_Symbol, PERIOD_H4, 0);
   if(t == levelsBar && levelsOk)
      return true;
   MqlRates r[];
   ArraySetAsSeries(r, true);
   int want = MathMax(Entry2, 300) + AtrPeriod + 5;
   int n = CopyRates(_Symbol, PERIOD_H4, 0, want, r);
   if(n < Entry2 + AtrPeriod + 2)
      return false;

   U1 = -DBL_MAX; L1 = DBL_MAX; U2 = -DBL_MAX; L2 = DBL_MAX;
   XU1 = -DBL_MAX; XL1 = DBL_MAX; XU2 = -DBL_MAX; XL2 = DBL_MAX;
   for(int i = 1; i <= Entry2 && i < n; i++)      // r[1] = dernière bougie close
     {
      if(i <= Entry1) { U1 = MathMax(U1, r[i].high); L1 = MathMin(L1, r[i].low); }
      if(i <= Exit1)  { XU1 = MathMax(XU1, r[i].high); XL1 = MathMin(XL1, r[i].low); }
      if(i <= Exit2)  { XU2 = MathMax(XU2, r[i].high); XL2 = MathMin(XL2, r[i].low); }
      U2 = MathMax(U2, r[i].high);
      L2 = MathMin(L2, r[i].low);
     }

   double atr = 0, sum = 0;
   int count = 0;
   for(int i = n - 2; i >= 1; i--)                // de la plus ancienne à la plus récente
     {
      double pc = r[i + 1].close;
      double tr = MathMax(r[i].high - r[i].low, MathMax(MathAbs(r[i].high - pc), MathAbs(r[i].low - pc)));
      count++;
      if(count <= AtrPeriod)
        {
         sum += tr;
         if(count == AtrPeriod)
            atr = sum / AtrPeriod;
        }
      else
         atr += (tr - atr) / AtrPeriod;
     }
   Ncur = atr;
   levelsOk = (atr > 0);
   levelsBar = t;
   return levelsOk;
  }

//+------------------------------------------------------------------+
int OnInit()
  {
   trade.SetExpertMagicNumber(Magic);
   trade.SetDeviationInPoints(SlippagePoints);
   trade.SetTypeFillingBySymbol(_Symbol);
   LoadState();
   int open = CountPositions();
   if(rSide != 0 && open == 0)
     {
      Print("État enregistré avec position, mais aucune position ouverte : remise à zéro.");
      rSide = 0; rUnits = 0;
      SaveState();
     }
   if(rSide == 0 && open > 0)
      Alert("TurtleH4 : ", open, " position(s) de ce programme existent sans état enregistré. ",
            "Fermez-les à la main ; aucune nouvelle entrée tant qu'elles sont ouvertes.");
   Print("TurtleH4 prêt sur ", _Symbol, ". Position : ", rSide, ", unités : ", rUnits,
         ", dernière cassure système 1 gagnante : ", vLastWin,
         ", spread habituel : ", DoubleToString(sprAvg, 0), " points (", sprCount, " mesures)");
   return INIT_SUCCEEDED;
  }

//+------------------------------------------------------------------+
void OnTick()
  {
   if(!UpdateLevels())
      return;
   MqlTick tk;
   if(!SymbolInfoTick(_Symbol, tk) || tk.bid <= 0 || tk.ask <= 0)
      return;
   double bid = tk.bid, ask = tk.ask;
   datetime m1 = iTime(_Symbol, PERIOD_M1, 0);
   TrackSpread(bid, ask, m1);
   bool rClosed = false, vClosed = false, changed = false;
   int open = CountPositions();

   // Stop exécuté côté serveur
   if(rSide != 0 && open == 0)
     {
      Print("Position fermée par le stop.");
      rSide = 0; rUnits = 0; rClosed = true; lastCloseBar = m1; changed = true;
     }

   // 1. Position réelle : sortie, sinon renforcement
   if(rSide != 0)
     {
      double chan = (rSide > 0) ? (rSys == 1 ? XL1 : XL2) : (rSys == 1 ? XU1 : XU2);
      double lvl  = (rSide > 0) ? MathMax(rStop, chan) : MathMin(rStop, chan);
      bool exitNow = (rSide > 0) ? (bid <= lvl) : (bid >= lvl);
      if(exitNow)
        {
         if(CloseAll())
           {
            Print("Sortie au niveau ", DoubleToString(lvl, _Digits));
            rSide = 0; rUnits = 0; rClosed = true; lastCloseBar = m1; changed = true;
           }
        }
      else if(rUnits < MaxUnits && ((rSide > 0) ? (bid >= rNext) : (bid <= rNext)) && SpreadOk())
        {
         double fill = 0;
         double ref  = (rSide > 0) ? ask : bid;
         if(OpenUnit(rSide, ref - rSide * StopN * rN, fill))
           {
            rUnits++;
            rStop = fill - rSide * StopN * rN;
            rNext = fill + rSide * AddN * rN;
            SetStops(rStop);
            Print("Unité ", rUnits, " ajoutée à ", DoubleToString(fill, _Digits));
            changed = true;
           }
        }
     }

   // 2. Suivi virtuel du système 1 : sortie
   if(vSide != 0)
     {
      double vlvl = (vSide > 0) ? MathMax(vStop, XL1) : MathMin(vStop, XU1);
      if((vSide > 0) ? (bid <= vlvl) : (bid >= vlvl))
        {
         vLastWin = (vSide * (bid - vEntry) > 0) ? 1 : 0;
         vSide = 0; vClosed = true; changed = true;
         pendS1 = 0;
        }
     }

   // 3. Nouvelles cassures
   int newS1 = 0, prevWin = vLastWin;
   if(vSide == 0 && !vClosed)
     {
      if(bid >= U1)
         newS1 = 1;
      else if(bid <= L1)
         newS1 = -1;
      if(newS1 != 0)
        {
         vSide = newS1; vEntry = bid; vStop = bid - newS1 * StopN * Ncur; changed = true;
         pendS1 = (prevWin != 1) ? newS1 : 0;
        }
     }

   if(rSide == 0 && !rClosed && lastCloseBar != m1 && open == 0)
     {
      int side = 0, sys = 0;
      // Signal système 1 : pris tout de suite, ou dès que le spread redevient normal,
      // tant que la cassure est en cours et que le prix est encore au-delà du niveau.
      if(pendS1 != 0 && vSide == pendS1 && ((pendS1 > 0) ? (bid >= vEntry) : (bid <= vEntry)))
        {
         side = pendS1; sys = 1;
        }
      else
        {
         if(bid >= U2)      { side = 1;  sys = 2; }
         else if(bid <= L2) { side = -1; sys = 2; }
        }
      if((side > 0 && !AllowLong) || (side < 0 && !AllowShort))
         side = 0;
      if(side != 0 && SpreadOk())
        {
         double lots = CalcLots(Ncur);
         if(sys == 1)
           {
            pendS1 = 0; changed = true;
           }
         if(lots > 0)
           {
            rLots = lots; rN = Ncur;
            double fill = 0;
            double ref  = (side > 0) ? ask : bid;
            if(OpenUnit(side, ref - side * StopN * rN, fill))
              {
               rSide = side; rSys = sys; rUnits = 1;
               rStop = fill - side * StopN * rN;
               rNext = fill + side * AddN * rN;
               SetStops(rStop);
               Print("Entrée système ", sys, (side > 0 ? " achat " : " vente "), DoubleToString(lots, 2),
                     " à ", DoubleToString(fill, _Digits), ", N = ", DoubleToString(rN, _Digits));
               changed = true;
              }
           }
        }
     }

   if(changed)
      SaveState();
  }
//+------------------------------------------------------------------+
