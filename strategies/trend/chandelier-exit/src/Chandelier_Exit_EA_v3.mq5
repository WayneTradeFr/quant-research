//+------------------------------------------------------------------+
//|                                       Chandelier_Exit_EA_v3.mq5  |
//|  Breakout sur clôtures + stop Chandelier (LeBeau), close-only.   |
//|  v2 : filtres ER/ADX, break-even, sorties d'invalidation.        |
//|  v3 : filtre de tendance EMA (long > EMA, short < EMA).          |
//|  XAUUSD / MGC, H1. Décisions à l'ouverture de la barre suivante. |
//+------------------------------------------------------------------+
#property copyright "Chandelier Exit EA v3"
#property version   "3.00"
#property strict

#include <Trade/Trade.mqh>

//--- Base
input ENUM_TIMEFRAMES InpTimeframe      = PERIOD_H1; // Timeframe de travail
input int             ChandelierPeriod  = 10;        // Nb de clôtures
input double          ATR_Mult          = 2.5;       // Multiplicateur ATR
input int             ATR_Period        = 14;        // Période ATR
input double          RiskPercent       = 1.0;       // Risque par trade (% equity)
input ulong           MagicNumber       = 20261127;  // Magic number
input int             SlippagePoints    = 30;        // Slippage max (points)
input bool            AllowLong         = true;
input bool            AllowShort        = true;

//--- Filtres d'entrée
input bool            UseERFilter       = true;      // Filtre Efficiency Ratio
input int             ER_Period         = 10;        // Période ER
input double          ER_EntryMin       = 0.30;      // ER minimum pour entrer
input bool            UseADXFilter      = true;      // Filtre ADX
input int             ADX_Period        = 14;        // Période ADX
input double          ADX_EntryMin      = 20.0;      // ADX minimum pour entrer
input bool            UseTrendFilter    = true;      // Filtre de tendance EMA (long > EMA, short < EMA)
input int             TrendEMA_Period   = 300;       // Période EMA (sur le timeframe de travail)

//--- Break-even
input bool            UseBE             = true;      // Break-even
input double          BE_TriggerR       = 1.0;       // Déclenchement à +X R
input double          BE_ExtraPoints    = 0.0;       // Points ajoutés au spread

//--- Sorties d'invalidation (sur clôture)
input bool            UseBreakLevelExit = true;      // Retour sous/sur le niveau cassé
input double          BreakBufferATR    = 0.0;       // Tolérance (x ATR) sur le niveau cassé
input bool            UseERExit         = true;      // Sortie si ER retombe
input double          ER_ExitMin        = 0.20;      // Seuil sortie ER (hystérésis < ER_EntryMin)
input bool            UseDIExit         = true;      // Sortie sur croisement DI contraire
input bool            UseADXExit        = false;     // Sortie si ADX trop bas
input double          ADX_ExitMin       = 17.0;      // Seuil sortie ADX
input bool            UseTimeStop       = false;     // Time stop
input int             TimeStopBars      = 10;        // Nb de barres max sans atteindre le gain
input double          TimeStopMinR      = 1.0;       // MFE minimum (R) à atteindre
input bool            UseGiveBack       = false;     // Give-back du MFE
input double          GB_ActivateR      = 1.5;       // Actif une fois MFE >= X R
input double          GB_Percent        = 45.0;      // % du pic rendu => sortie

//--- Limite de perte journalière
input bool            UseDailyLimit     = true;      // Activer la limite journalière
input double          DailyLossPercent  = 2.0;       // Perte max du jour (% du solde de début de jour)
input bool            CloseOnDailyLimit = true;      // Fermer la position ouverte si limite atteinte

//--- Globals
bool     g_dailyHit  = false;
CTrade   trade;
int      atrHandle = INVALID_HANDLE;
int      adxHandle = INVALID_HANDLE;
int      emaHandle = INVALID_HANDLE;
datetime lastBarTime = 0;

// État du trade en cours
double   g_R          = 0.0;   // distance de risque initiale (prix)
double   g_level      = 0.0;   // niveau cassé à l'entrée
double   g_mfeR       = 0.0;   // meilleur gain atteint (en R)

//+------------------------------------------------------------------+
string GV(const string k) { return StringFormat("CHX3_%I64u_%s_%s", MagicNumber, _Symbol, k); }

void SaveState()
{
   GlobalVariableSet(GV("R"), g_R);
   GlobalVariableSet(GV("lvl"), g_level);
   GlobalVariableSet(GV("mfe"), g_mfeR);
}
void LoadState()
{
   g_R     = GlobalVariableCheck(GV("R"))   ? GlobalVariableGet(GV("R"))   : 0.0;
   g_level = GlobalVariableCheck(GV("lvl")) ? GlobalVariableGet(GV("lvl")) : 0.0;
   g_mfeR  = GlobalVariableCheck(GV("mfe")) ? GlobalVariableGet(GV("mfe")) : 0.0;
}
void ClearState()
{
   g_R = 0.0; g_level = 0.0; g_mfeR = 0.0;
   GlobalVariableDel(GV("R"));
   GlobalVariableDel(GV("lvl"));
   GlobalVariableDel(GV("mfe"));
}

//+------------------------------------------------------------------+
int OnInit()
{
   if(ChandelierPeriod < 2 || ATR_Period < 1 || ATR_Mult <= 0.0 || RiskPercent <= 0.0 ||
      ER_Period < 2 || ADX_Period < 2 || TrendEMA_Period < 2)
   {
      Print("Paramètres invalides.");
      return INIT_PARAMETERS_INCORRECT;
   }
   if(ER_ExitMin > ER_EntryMin)
      Print("Attention : ER_ExitMin > ER_EntryMin (pas d'hystérésis).");

   atrHandle = iATR(_Symbol, InpTimeframe, ATR_Period);
   adxHandle = iADX(_Symbol, InpTimeframe, ADX_Period);
   emaHandle = iMA(_Symbol, InpTimeframe, TrendEMA_Period, 0, MODE_EMA, PRICE_CLOSE);
   if(atrHandle == INVALID_HANDLE || adxHandle == INVALID_HANDLE || emaHandle == INVALID_HANDLE)
   {
      Print("Erreur création indicateurs : ", GetLastError());
      return INIT_FAILED;
   }

   trade.SetExpertMagicNumber(MagicNumber);
   trade.SetDeviationInPoints(SlippagePoints);
   trade.SetTypeFillingBySymbol(_Symbol);
   LoadState();
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   if(atrHandle != INVALID_HANDLE) IndicatorRelease(atrHandle);
   if(adxHandle != INVALID_HANDLE) IndicatorRelease(adxHandle);
   if(emaHandle != INVALID_HANDLE) IndicatorRelease(emaHandle);
}

//+------------------------------------------------------------------+
bool IsNewBar()
{
   datetime t = iTime(_Symbol, InpTimeframe, 0);
   if(t == 0) return false;
   if(t != lastBarTime) { lastBarTime = t; return true; }
   return false;
}

//+------------------------------------------------------------------+
//| Chandelier sur clôtures (shifts 1..N)                            |
//+------------------------------------------------------------------+
bool CalculateChandelier(double &chLong, double &chShort, double &atrVal)
{
   double closes[];
   ArraySetAsSeries(closes, false);
   if(CopyClose(_Symbol, InpTimeframe, 1, ChandelierPeriod, closes) != ChandelierPeriod)
      return false;

   double atr[];
   ArraySetAsSeries(atr, true);
   if(CopyBuffer(atrHandle, 0, 1, 1, atr) != 1 || atr[0] <= 0.0)
      return false;

   atrVal  = atr[0];
   chLong  = closes[ArrayMaximum(closes)] - ATR_Mult * atrVal;
   chShort = closes[ArrayMinimum(closes)] + ATR_Mult * atrVal;
   return true;
}

//+------------------------------------------------------------------+
//| Niveaux de breakout : N clôtures précédant Close[1] (shifts 2..) |
//+------------------------------------------------------------------+
bool GetBreakoutLevels(double &hhClose, double &llClose)
{
   double closes[];
   ArraySetAsSeries(closes, false);
   if(CopyClose(_Symbol, InpTimeframe, 2, ChandelierPeriod, closes) != ChandelierPeriod)
      return false;
   hhClose = closes[ArrayMaximum(closes)];
   llClose = closes[ArrayMinimum(closes)];
   return true;
}

//+------------------------------------------------------------------+
//| Efficiency Ratio (Kaufman) sur clôtures, shift 1 = plus récente |
//+------------------------------------------------------------------+
bool CalculateER(double &er)
{
   double c[];
   ArraySetAsSeries(c, false);
   int n = ER_Period;
   if(CopyClose(_Symbol, InpTimeframe, 1, n + 1, c) != n + 1) return false;

   double net = MathAbs(c[n] - c[0]);
   double sum = 0.0;
   for(int i = 1; i <= n; i++) sum += MathAbs(c[i] - c[i - 1]);
   er = (sum > 0.0) ? net / sum : 0.0;
   return true;
}

//+------------------------------------------------------------------+
//| ADX, +DI, -DI sur la dernière barre clôturée                     |
//+------------------------------------------------------------------+
bool CalculateADX(double &adx, double &pdi, double &mdi)
{
   double a[], p[], m[];
   ArraySetAsSeries(a, true); ArraySetAsSeries(p, true); ArraySetAsSeries(m, true);
   if(CopyBuffer(adxHandle, 0, 1, 1, a) != 1) return false;
   if(CopyBuffer(adxHandle, 1, 1, 1, p) != 1) return false;
   if(CopyBuffer(adxHandle, 2, 1, 1, m) != 1) return false;
   adx = a[0]; pdi = p[0]; mdi = m[0];
   return true;
}

//+------------------------------------------------------------------+
//| EMA de tendance sur la dernière barre clôturée                   |
//+------------------------------------------------------------------+
bool CalculateTrendEMA(double &ema)
{
   double e[];
   ArraySetAsSeries(e, true);
   if(CopyBuffer(emaHandle, 0, 1, 1, e) != 1 || e[0] <= 0.0) return false;
   ema = e[0];
   return true;
}

//+------------------------------------------------------------------+
bool GetPosition(ENUM_POSITION_TYPE &type, double &sl, double &openPrice,
                 datetime &openTime, ulong &ticket)
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      if((ulong)PositionGetInteger(POSITION_MAGIC) != MagicNumber) continue;

      type      = (ENUM_POSITION_TYPE)PositionGetInteger(POSITION_TYPE);
      sl        = PositionGetDouble(POSITION_SL);
      openPrice = PositionGetDouble(POSITION_PRICE_OPEN);
      openTime  = (datetime)PositionGetInteger(POSITION_TIME);
      ticket    = tk;
      return true;
   }
   return false;
}

//+------------------------------------------------------------------+
double CalcLots(ENUM_ORDER_TYPE orderType, double price, double sl)
{
   double lossPerLot = 0.0;
   if(!OrderCalcProfit(orderType, _Symbol, 1.0, price, sl, lossPerLot)) return 0.0;
   lossPerLot = MathAbs(lossPerLot);
   if(lossPerLot <= 0.0) return 0.0;

   double riskMoney = AccountInfoDouble(ACCOUNT_EQUITY) * RiskPercent / 100.0;
   double lots      = riskMoney / lossPerLot;

   double step   = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double minLot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double maxLot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);

   if(step > 0.0) lots = MathFloor(lots / step + 1e-9) * step;
   if(lots < minLot)
   {
      PrintFormat("Lot calculé %.4f < min %.4f : trade ignoré.", lots, minLot);
      return 0.0;
   }
   lots = MathMin(lots, maxLot);

   double margin = 0.0;
   if(OrderCalcMargin(orderType, _Symbol, lots, price, margin) &&
      margin > AccountInfoDouble(ACCOUNT_MARGIN_FREE))
   {
      Print("Marge libre insuffisante : trade ignoré.");
      return 0.0;
   }
   return NormalizeDouble(lots, 2);
}

double MinStopDistance()
{
   long lvl    = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL);
   long freeze = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_FREEZE_LEVEL);
   return (double)MathMax(lvl, freeze) * _Point;
}

//+------------------------------------------------------------------+
//| Resserre le SL vers "candidate" (jamais l'inverse)               |
//+------------------------------------------------------------------+
void TightenStop(ulong ticket, ENUM_POSITION_TYPE type, double currentSL, double candidate)
{
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double minDist = MinStopDistance();
   double newSL = NormalizeDouble(candidate, _Digits);

   if(type == POSITION_TYPE_BUY)
   {
      if((currentSL == 0.0 || newSL > currentSL) && newSL < bid - minDist)
         trade.PositionModify(ticket, newSL, 0.0);
   }
   else
   {
      if((currentSL == 0.0 || newSL < currentSL) && newSL > ask + minDist)
         trade.PositionModify(ticket, newSL, 0.0);
   }
}

//+------------------------------------------------------------------+
//| Raison de sortie "thèse invalide" ("" si thèse toujours valide)  |
//+------------------------------------------------------------------+
string CheckInvalidation(ENUM_POSITION_TYPE type, double entry, datetime openTime,
                         double close1, double atrVal,
                         double er, bool erOK, double adx, double pdi, double mdi, bool adxOK)
{
   bool isLong = (type == POSITION_TYPE_BUY);
   double curR = (g_R > 0.0) ? (isLong ? (close1 - entry) : (entry - close1)) / g_R : 0.0;

   // 1) Retour dans le range
   if(UseBreakLevelExit && g_level > 0.0)
   {
      double buf = BreakBufferATR * atrVal;
      if(isLong  && close1 < g_level - buf) return "retour sous le niveau cassé";
      if(!isLong && close1 > g_level + buf) return "retour au-dessus du niveau cassé";
   }
   // 2) Régime : ER
   if(UseERExit && erOK && er < ER_ExitMin) return "ER sous le seuil de sortie";
   // 3) DI contraire / ADX bas
   if(adxOK)
   {
      if(UseDIExit)
      {
         if(isLong  && mdi > pdi) return "-DI > +DI";
         if(!isLong && pdi > mdi) return "+DI > -DI";
      }
      if(UseADXExit && adx < ADX_ExitMin) return "ADX sous le seuil de sortie";
   }
   // 4) Time stop
   if(UseTimeStop && g_R > 0.0)
   {
      int held = iBarShift(_Symbol, InpTimeframe, openTime, false);
      if(held >= TimeStopBars && g_mfeR < TimeStopMinR) return "time stop";
   }
   // 5) Give-back
   if(UseGiveBack && g_R > 0.0 && g_mfeR >= GB_ActivateR)
   {
      if(curR <= g_mfeR * (1.0 - GB_Percent / 100.0)) return "give-back du MFE";
   }
   return "";
}

//+------------------------------------------------------------------+
//| Limite de perte journalière                                      |
//| Solde de début de jour = solde actuel - PnL réalisé du jour      |
//| (tous symboles, jour = jour serveur). PnL du jour = equity -     |
//| solde de début de jour, donc le flottant est inclus.             |
//+------------------------------------------------------------------+
double DayStartBalance()
{
   MqlDateTime d;
   TimeToStruct(TimeCurrent(), d);
   d.hour = 0; d.min = 0; d.sec = 0;
   datetime dayStart = StructToTime(d);

   double bal = AccountInfoDouble(ACCOUNT_BALANCE);
   if(!HistorySelect(dayStart, TimeCurrent() + 60)) return bal;

   double realized = 0.0;
   for(int i = HistoryDealsTotal() - 1; i >= 0; i--)
   {
      ulong tk = HistoryDealGetTicket(i);
      if(tk == 0) continue;
      long type = HistoryDealGetInteger(tk, DEAL_TYPE);
      if(type != DEAL_TYPE_BUY && type != DEAL_TYPE_SELL) continue;
      realized += HistoryDealGetDouble(tk, DEAL_PROFIT)
                + HistoryDealGetDouble(tk, DEAL_SWAP)
                + HistoryDealGetDouble(tk, DEAL_COMMISSION)
                + HistoryDealGetDouble(tk, DEAL_FEE);
   }
   return bal - realized;
}

void UpdateDailyLimit()
{
   static datetime lastCheck = 0;
   datetime now = TimeCurrent();
   if(now - lastCheck < 5) return;   // throttle : 1 calcul / 5 s
   lastCheck = now;

   double startBal = DayStartBalance();
   if(startBal <= 0.0) return;
   double pnlPct = (AccountInfoDouble(ACCOUNT_EQUITY) - startBal) / startBal * 100.0;

   bool hit = (pnlPct <= -DailyLossPercent);
   if(hit && !g_dailyHit)
      PrintFormat("Limite journalière atteinte : %.2f%% (seuil -%.2f%%). Plus d'entrée aujourd'hui.",
                  pnlPct, DailyLossPercent);
   g_dailyHit = hit;
}

void CloseEAPositions()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong tk = PositionGetTicket(i);
      if(tk == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      if((ulong)PositionGetInteger(POSITION_MAGIC) != MagicNumber) continue;
      if(trade.PositionClose(tk)) ClearState();
      else Print("Erreur fermeture (limite journalière) : ", trade.ResultRetcodeDescription());
   }
}

//+------------------------------------------------------------------+
void OnTick()
{
   // Risk limit : vérifié à chaque tick (hors logique close-only)
   if(UseDailyLimit)
   {
      UpdateDailyLimit();
      if(g_dailyHit && CloseOnDailyLimit && PositionsTotal() > 0)
         CloseEAPositions();
   }

   if(!IsNewBar()) return;

   double chLong, chShort, atrVal;
   if(!CalculateChandelier(chLong, chShort, atrVal)) return;

   double hhClose, llClose;
   if(!GetBreakoutLevels(hhClose, llClose)) return;

   double er = 0.0, adx = 0.0, pdi = 0.0, mdi = 0.0;
   bool erOK  = CalculateER(er);
   bool adxOK = CalculateADX(adx, pdi, mdi);

   double close1 = iClose(_Symbol, InpTimeframe, 1);

   //--- 1) Gestion de la position ouverte
   ENUM_POSITION_TYPE pType;
   double   pSL, pEntry;
   datetime pTime;
   ulong    pTicket;

   if(GetPosition(pType, pSL, pEntry, pTime, pTicket))
   {
      bool isLong = (pType == POSITION_TYPE_BUY);

      // État perdu (redémarrage sans GlobalVariable) : reconstruction approximative
      if(g_R <= 0.0)
      {
         g_R = (pSL > 0.0) ? MathAbs(pEntry - pSL) : ATR_Mult * atrVal;
         g_level = pEntry;
      }

      // MFE sur la barre qui vient de clôturer
      if(g_R > 0.0)
      {
         double fav = isLong ? (iHigh(_Symbol, InpTimeframe, 1) - pEntry)
                             : (pEntry - iLow(_Symbol, InpTimeframe, 1));
         g_mfeR = MathMax(g_mfeR, fav / g_R);
         SaveState();
      }

      // Sortie Chandelier (clôture)
      bool chExit = (isLong && close1 < chLong) || (!isLong && close1 > chShort);
      string reason = chExit ? "Chandelier" : "";

      // Sortie thèse invalide
      if(reason == "")
         reason = CheckInvalidation(pType, pEntry, pTime, close1, atrVal,
                                    er, erOK, adx, pdi, mdi, adxOK);

      if(reason != "")
      {
         PrintFormat("Sortie (%s) | MFE=%.2fR", reason, g_mfeR);
         if(trade.PositionClose(pTicket))
            ClearState();
         else
            Print("Erreur fermeture : ", trade.ResultRetcodeDescription());
         return; // pas de nouvelle entrée sur cette barre
      }

      // Trailing + break-even : le SL ne fait que se resserrer
      double candidate = isLong ? chLong : chShort;
      if(UseBE && g_R > 0.0 && g_mfeR >= BE_TriggerR)
      {
         double spread = SymbolInfoDouble(_Symbol, SYMBOL_ASK) - SymbolInfoDouble(_Symbol, SYMBOL_BID);
         double off    = spread + BE_ExtraPoints * _Point;
         double beSL   = isLong ? pEntry + off : pEntry - off;
         candidate     = isLong ? MathMax(candidate, beSL) : MathMin(candidate, beSL);
      }
      TightenStop(pTicket, pType, pSL, candidate);
      return;
   }
   else if(g_R > 0.0)
      ClearState(); // position fermée par SL/TP broker

   //--- 2) Filtres d'entrée
   if(UseDailyLimit && g_dailyHit) return;   // limite journalière atteinte
   if(UseERFilter  && (!erOK  || er  < ER_EntryMin))  return;
   if(UseADXFilter && (!adxOK || adx < ADX_EntryMin)) return;

   // Filtre de tendance : longs au-dessus de l'EMA, shorts en dessous
   bool trendLongOK = true, trendShortOK = true;
   if(UseTrendFilter)
   {
      double ema = 0.0;
      if(!CalculateTrendEMA(ema)) return;
      trendLongOK  = (close1 > ema);
      trendShortOK = (close1 < ema);
   }

   //--- 3) Entrées (market à l'open de la barre courante)
   if(AllowLong && trendLongOK && close1 > hhClose)
   {
      double price = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
      double sl    = NormalizeDouble(chLong, _Digits);
      if(price - sl > MinStopDistance())
      {
         double lots = CalcLots(ORDER_TYPE_BUY, price, sl);
         if(lots > 0.0)
         {
            if(trade.Buy(lots, _Symbol, price, sl, 0.0, "Chandelier v3 Long"))
            {
               g_R = price - sl; g_level = hhClose; g_mfeR = 0.0; SaveState();
            }
            else Print("Erreur BUY : ", trade.ResultRetcodeDescription());
         }
      }
      return;
   }

   if(AllowShort && trendShortOK && close1 < llClose)
   {
      double price = SymbolInfoDouble(_Symbol, SYMBOL_BID);
      double sl    = NormalizeDouble(chShort, _Digits);
      if(sl - price > MinStopDistance())
      {
         double lots = CalcLots(ORDER_TYPE_SELL, price, sl);
         if(lots > 0.0)
         {
            if(trade.Sell(lots, _Symbol, price, sl, 0.0, "Chandelier v3 Short"))
            {
               g_R = sl - price; g_level = llClose; g_mfeR = 0.0; SaveState();
            }
            else Print("Erreur SELL : ", trade.ResultRetcodeDescription());
         }
      }
   }
}
//+------------------------------------------------------------------+
