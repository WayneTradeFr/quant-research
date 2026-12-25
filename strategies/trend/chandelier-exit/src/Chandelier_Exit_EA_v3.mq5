//+------------------------------------------------------------------+
//|                                       Chandelier_Exit_EA_v3.mq5  |
//|  Breakout on closes + Chandelier stop (LeBeau), close-only.      |
//|  v2: ER/ADX filters, break-even, invalidation exits.             |
//|  v3: EMA trend filter (long > EMA, short < EMA).                 |
//|  BTCUSD, H1. Decisions at the next bar open.                     |
//+------------------------------------------------------------------+
#property copyright "Chandelier Exit EA v3"
#property version   "3.00"
#property strict

#include <Trade/Trade.mqh>

//--- Base
input ENUM_TIMEFRAMES InpTimeframe      = PERIOD_H1; // Working timeframe
input int             ChandelierPeriod  = 10;        // Number of closes
input double          ATR_Mult          = 2.5;       // ATR multiplier
input int             ATR_Period        = 14;        // ATR period
input double          RiskPercent       = 1.0;       // Risk per trade (% of equity)
input ulong           MagicNumber       = 20261127;  // Magic number
input int             SlippagePoints    = 30;        // Max slippage (points)
input bool            AllowLong         = true;
input bool            AllowShort        = true;

//--- Entry filters
input bool            UseERFilter       = true;      // Efficiency Ratio filter
input int             ER_Period         = 10;        // ER period
input double          ER_EntryMin       = 0.30;      // Minimum ER to enter
input bool            UseADXFilter      = true;      // ADX filter
input int             ADX_Period        = 14;        // ADX period
input double          ADX_EntryMin      = 20.0;      // Minimum ADX to enter
input bool            UseTrendFilter    = true;      // EMA trend filter (long > EMA, short < EMA)
input int             TrendEMA_Period   = 300;       // EMA period (on the working timeframe)

//--- Break-even
input bool            UseBE             = true;      // Break-even
input double          BE_TriggerR       = 1.0;       // Trigger at +X R
input double          BE_ExtraPoints    = 0.0;       // Points added to the spread

//--- Invalidation exits (on close)
input bool            UseBreakLevelExit = true;      // Return below/above the broken level
input double          BreakBufferATR    = 0.0;       // Tolerance (x ATR) on the broken level
input bool            UseERExit         = true;      // Exit if ER falls back
input double          ER_ExitMin        = 0.20;      // ER exit threshold (hysteresis < ER_EntryMin)
input bool            UseDIExit         = true;      // Exit on opposite DI cross
input bool            UseADXExit        = false;     // Exit if ADX too low
input double          ADX_ExitMin       = 17.0;      // ADX exit threshold
input bool            UseTimeStop       = false;     // Time stop
input int             TimeStopBars      = 10;        // Max bars without reaching the gain
input double          TimeStopMinR      = 1.0;       // Minimum MFE (R) to reach
input bool            UseGiveBack       = false;     // MFE give-back
input double          GB_ActivateR      = 1.5;       // Active once MFE >= X R
input double          GB_Percent        = 45.0;      // % of peak given back => exit

//--- Daily loss limit
input bool            UseDailyLimit     = true;      // Enable the daily limit
input double          DailyLossPercent  = 2.0;       // Max daily loss (% of start-of-day balance)
input bool            CloseOnDailyLimit = true;      // Close the open position if the limit is hit

//--- Globals
bool     g_dailyHit  = false;
CTrade   trade;
int      atrHandle = INVALID_HANDLE;
int      adxHandle = INVALID_HANDLE;
int      emaHandle = INVALID_HANDLE;
datetime lastBarTime = 0;

// Current-trade state
double   g_R          = 0.0;   // initial risk distance (price)
double   g_level      = 0.0;   // broken level at entry
double   g_mfeR       = 0.0;   // best gain reached (in R)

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
      Print("Invalid parameters.");
      return INIT_PARAMETERS_INCORRECT;
   }
   if(ER_ExitMin > ER_EntryMin)
      Print("Warning: ER_ExitMin > ER_EntryMin (no hysteresis).");

   atrHandle = iATR(_Symbol, InpTimeframe, ATR_Period);
   adxHandle = iADX(_Symbol, InpTimeframe, ADX_Period);
   emaHandle = iMA(_Symbol, InpTimeframe, TrendEMA_Period, 0, MODE_EMA, PRICE_CLOSE);
   if(atrHandle == INVALID_HANDLE || adxHandle == INVALID_HANDLE || emaHandle == INVALID_HANDLE)
   {
      Print("Error creating indicators: ", GetLastError());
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
//| Chandelier on closes (shifts 1..N)                               |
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
//| Breakout levels: N closes before Close[1] (shifts 2..)           |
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
//| Efficiency Ratio (Kaufman) on closes, shift 1 = most recent      |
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
//| ADX, +DI, -DI on the last closed bar                             |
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
//| Trend EMA on the last closed bar                                 |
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
      PrintFormat("Computed lot %.4f < min %.4f: trade skipped.", lots, minLot);
      return 0.0;
   }
   lots = MathMin(lots, maxLot);

   double margin = 0.0;
   if(OrderCalcMargin(orderType, _Symbol, lots, price, margin) &&
      margin > AccountInfoDouble(ACCOUNT_MARGIN_FREE))
   {
      Print("Insufficient free margin: trade skipped.");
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
//| Tighten the SL toward "candidate" (never the reverse)            |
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
//| "Thesis invalidated" exit reason ("" if thesis still valid)      |
//+------------------------------------------------------------------+
string CheckInvalidation(ENUM_POSITION_TYPE type, double entry, datetime openTime,
                         double close1, double atrVal,
                         double er, bool erOK, double adx, double pdi, double mdi, bool adxOK)
{
   bool isLong = (type == POSITION_TYPE_BUY);
   double curR = (g_R > 0.0) ? (isLong ? (close1 - entry) : (entry - close1)) / g_R : 0.0;

   // 1) Return into the range
   if(UseBreakLevelExit && g_level > 0.0)
   {
      double buf = BreakBufferATR * atrVal;
      if(isLong  && close1 < g_level - buf) return "back below the broken level";
      if(!isLong && close1 > g_level + buf) return "back above the broken level";
   }
   // 2) Regime: ER
   if(UseERExit && erOK && er < ER_ExitMin) return "ER below the exit threshold";
   // 3) Opposite DI / low ADX
   if(adxOK)
   {
      if(UseDIExit)
      {
         if(isLong  && mdi > pdi) return "-DI > +DI";
         if(!isLong && pdi > mdi) return "+DI > -DI";
      }
      if(UseADXExit && adx < ADX_ExitMin) return "ADX below the exit threshold";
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
      if(curR <= g_mfeR * (1.0 - GB_Percent / 100.0)) return "MFE give-back";
   }
   return "";
}

//+------------------------------------------------------------------+
//| Daily loss limit                                                 |
//| Start-of-day balance = current balance - realised PnL today      |
//| (all symbols, day = server day). Daily PnL = equity -            |
//| start-of-day balance, so floating PnL is included.               |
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
   if(now - lastCheck < 5) return;   // throttle: 1 calculation / 5 s
   lastCheck = now;

   double startBal = DayStartBalance();
   if(startBal <= 0.0) return;
   double pnlPct = (AccountInfoDouble(ACCOUNT_EQUITY) - startBal) / startBal * 100.0;

   bool hit = (pnlPct <= -DailyLossPercent);
   if(hit && !g_dailyHit)
      PrintFormat("Daily limit reached: %.2f%% (threshold -%.2f%%). No more entries today.",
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
      else Print("Close error (daily limit): ", trade.ResultRetcodeDescription());
   }
}

//+------------------------------------------------------------------+
void OnTick()
{
   // Risk limit: checked every tick (outside close-only logic)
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

   //--- 1) Open-position management
   ENUM_POSITION_TYPE pType;
   double   pSL, pEntry;
   datetime pTime;
   ulong    pTicket;

   if(GetPosition(pType, pSL, pEntry, pTime, pTicket))
   {
      bool isLong = (pType == POSITION_TYPE_BUY);

      // State lost (restart without GlobalVariable): approximate reconstruction
      if(g_R <= 0.0)
      {
         g_R = (pSL > 0.0) ? MathAbs(pEntry - pSL) : ATR_Mult * atrVal;
         g_level = pEntry;
      }

      // MFE on the bar that just closed
      if(g_R > 0.0)
      {
         double fav = isLong ? (iHigh(_Symbol, InpTimeframe, 1) - pEntry)
                             : (pEntry - iLow(_Symbol, InpTimeframe, 1));
         g_mfeR = MathMax(g_mfeR, fav / g_R);
         SaveState();
      }

      // Chandelier exit (close)
      bool chExit = (isLong && close1 < chLong) || (!isLong && close1 > chShort);
      string reason = chExit ? "Chandelier" : "";

      // Thesis-invalidated exit
      if(reason == "")
         reason = CheckInvalidation(pType, pEntry, pTime, close1, atrVal,
                                    er, erOK, adx, pdi, mdi, adxOK);

      if(reason != "")
      {
         PrintFormat("Exit (%s) | MFE=%.2fR", reason, g_mfeR);
         if(trade.PositionClose(pTicket))
            ClearState();
         else
            Print("Close error: ", trade.ResultRetcodeDescription());
         return; // no new entry on this bar
      }

      // Trailing + break-even: the SL only tightens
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
      ClearState(); // position closed by broker SL/TP

   //--- 2) Entry filters
   if(UseDailyLimit && g_dailyHit) return;   // daily limit reached
   if(UseERFilter  && (!erOK  || er  < ER_EntryMin))  return;
   if(UseADXFilter && (!adxOK || adx < ADX_EntryMin)) return;

   // Trend filter: longs above the EMA, shorts below
   bool trendLongOK = true, trendShortOK = true;
   if(UseTrendFilter)
   {
      double ema = 0.0;
      if(!CalculateTrendEMA(ema)) return;
      trendLongOK  = (close1 > ema);
      trendShortOK = (close1 < ema);
   }

   //--- 3) Entries (market at the current bar open)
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
            else Print("BUY error: ", trade.ResultRetcodeDescription());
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
            else Print("SELL error: ", trade.ResultRetcodeDescription());
         }
      }
   }
}
//+------------------------------------------------------------------+
