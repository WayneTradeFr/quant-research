//+------------------------------------------------------------------+
//| ADX_DMI_EA.mq5                                                   |
//| ADX/DMI close-only: signal on bar 1 (closed),                    |
//| execution at the next bar open (= "market on close")             |
//| CFD and futures (MGC) compatible: sizing via tick value/size     |
//+------------------------------------------------------------------+
#property strict
#property version "1.30"
#include <Trade/Trade.mqh>

input group "=== ADX / DMI ==="
input int    InpADXPeriod   = 14;
input double InpADXEntry    = 25.0;   // ADX > threshold to enter
input int    InpRiseBars    = 2;      // ADX rising for N closes
input double InpDISpread    = 5.0;    // minimum +DI / -DI spread
input double InpADXExit     = 20.0;   // exit if ADX < threshold

input group "=== Stop / Exhaustion ==="
input int    InpATRPeriod   = 14;
input double InpSLATR       = 1.5;    // initial stop = N x ATR
input double InpExhProfitATR= 1.5;    // exhaustion: profit > N x ATR
input int    InpExhBars     = 3;      // ... and ADX falling for N closes
input double InpPartialPct  = 50.0;   // % closed at exhaustion
input int    InpChandN      = 10;     // Chandelier: highest/lowest close over N bars
input double InpChandATR    = 2.5;    // Chandelier: x ATR

input group "=== Risk ==="
input double InpRiskPct     = 1.0;    // % of equity risked per trade
input double InpMaxSpreadPts= 0;      // 0 = off
input double InpMarginMaxPct= 50.0;   // max margin used after entry (%)

input group "=== Risk-reduction options (all OFF by default) ==="
input bool   InpUseADXScale   = false;  // 1) reduced risk if ADX is weak
input double InpADXScaleThr   = 25.0;   //    ADX[1] < threshold -> risk x multiplier
input double InpADXScaleMult  = 0.5;
input bool   InpUseEquityDD   = false;  // 2) reduced risk if equity below its high
input double InpEqDDPct       = 8.0;    //    equity DD (%) trigger
input double InpEqDDMult      = 0.5;
input bool   InpUseDailyLoss  = false;  // 3) daily loss cap (server day)
input double InpDailyLossPct  = 2.0;    //    stop entries if equity < day start - X %
input bool   InpUseStagnation = false;  // 4) stagnation exit
input int    InpStagBars      = 12;     //    after N bars...
input double InpStagR         = 0.5;    //    ...if profit < X R (before exhaustion)
input bool   InpUseVolFilter  = false;  // 5) volatility filter
input int    InpVolSlowATR    = 50;     //    slow ATR
input double InpVolMinRatio   = 0.8;    //    entry if ATR(fast)/ATR(slow) >= threshold
input bool   InpUseUSProtect  = false;  // 6) break-even before the US session (winners only)
input int    InpUSProtectHour = 15;     //    server hour of the triggering bar
input double InpUSProtectMinR = 0.5;    //    minimum profit (in R) to move to BE
input int    InpUSBEOffsetPts = 0;      //    BE offset (points, shared by 6 and 6c)
input bool   InpUseBEAll      = false;  // 6c) break-even at ALL hours
input double InpBEAllMinR     = 1.0;    //    minimum profit (in R) to move to BE
input bool   InpUseUSFlat     = false;  // 6b) full close at the chosen hour (comparison test)
input int    InpUSFlatHour    = 15;     //    server hour (no new entry on this bar)

input group "=== Session (SERVER TIME) ==="
input bool   InpUseSession  = false;
input int    InpStartHour   = 8;
input int    InpEndHour     = 22;

input group "=== Miscellaneous ==="
input long   InpMagic       = 20261028;
input int    InpDeviation   = 30;

CTrade   trade;
int      hADX = INVALID_HANDLE, hATR = INVALID_HANDLE, hATRs = INVALID_HANDLE;
datetime lastBar = 0;
double   eqPeak = 0;        // equity high (option 2)
double   dayEq = 0;         // equity at day start (option 3)
datetime dayStamp = 0;
string   PeakGV() { return "ADXDMIPK_" + IntegerToString(InpMagic); }   // prefix distinct from GVPrefix()

//+------------------------------------------------------------------+
int OnInit()
{
   hADX = iADX(_Symbol, _Period, InpADXPeriod);
   hATR = iATR(_Symbol, _Period, InpATRPeriod);
   if(hADX == INVALID_HANDLE || hATR == INVALID_HANDLE) return INIT_FAILED;
   if(InpRiseBars < 1 || InpExhBars < 1 || InpChandN < 2) return INIT_PARAMETERS_INCORRECT;
   if(InpADXExit >= InpADXEntry) return INIT_PARAMETERS_INCORRECT;   // avoid inconsistent passes in optimisation
   if(InpUSProtectHour < 0 || InpUSProtectHour > 23 || InpUSFlatHour < 0 || InpUSFlatHour > 23) return INIT_PARAMETERS_INCORRECT;
   if(InpUseVolFilter)
   {
      hATRs = iATR(_Symbol, _Period, InpVolSlowATR);
      if(hATRs == INVALID_HANDLE) return INIT_FAILED;
   }
   eqPeak = AccountInfoDouble(ACCOUNT_EQUITY);
   if(!MQLInfoInteger(MQL_TESTER) && GlobalVariableCheck(PeakGV()))
      eqPeak = MathMax(eqPeak, GlobalVariableGet(PeakGV()));
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(InpDeviation);
   trade.SetTypeFillingBySymbol(_Symbol);
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   if(hADX != INVALID_HANDLE) IndicatorRelease(hADX);
   if(hATR != INVALID_HANDLE) IndicatorRelease(hATR);
   if(hATRs != INVALID_HANDLE) IndicatorRelease(hATRs);
}

//+------------------------------------------------------------------+
string GVName(ulong id) { return "ADXDMI_" + IntegerToString(InpMagic) + "_" + (string)id; }
string GVPrefix()       { return "ADXDMI_" + IntegerToString(InpMagic) + "_"; }

bool HasPosition(ulong &ticket)
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) == _Symbol && PositionGetInteger(POSITION_MAGIC) == InpMagic)
      { ticket = t; return true; }
   }
   return false;
}

bool SessionOK()
{
   if(!InpUseSession) return true;
   MqlDateTime d; TimeToStruct(TimeCurrent(), d);
   if(InpStartHour <= InpEndHour) return (d.hour >= InpStartHour && d.hour < InpEndHour);
   return (d.hour >= InpStartHour || d.hour < InpEndHour);
}

double CalcLots(double slDist, double riskMult = 1.0)
{
   double tickSize  = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   double tickValue = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE_LOSS);
   if(tickValue <= 0) tickValue = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double vmin = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double vmax = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   if(tickSize <= 0 || tickValue <= 0 || step <= 0 || slDist <= 0) return 0;

   double riskMoney  = AccountInfoDouble(ACCOUNT_EQUITY) * InpRiskPct / 100.0 * riskMult;
   double lossPerLot = slDist / tickSize * tickValue;
   double lots = MathFloor(riskMoney / lossPerLot / step) * step;
   if(lots < vmin)
   {
      PrintFormat("Skip: lot %.4f < min %.4f (risk %.2f too small for this stop)", lots, vmin, riskMoney);
      return 0;
   }
   return MathMin(lots, vmax);
}

bool MarginOK(ENUM_ORDER_TYPE type, double lots, double price)
{
   double margin;
   if(!OrderCalcMargin(type, _Symbol, lots, price, margin)) return false;
   if(margin > AccountInfoDouble(ACCOUNT_MARGIN_FREE)) return false;
   return (AccountInfoDouble(ACCOUNT_MARGIN) + margin) / AccountInfoDouble(ACCOUNT_EQUITY) * 100.0 <= InpMarginMaxPct;
}

//+------------------------------------------------------------------+
void OnTick()
{
   datetime bt = iTime(_Symbol, _Period, 0);
   if(bt == lastBar) return;          // close-only: one evaluation per new bar
   lastBar = bt;

   int need = MathMax(InpRiseBars, InpExhBars) + 3;
   double adx[], pdi[], mdi[], atr[];
   ArraySetAsSeries(adx, true); ArraySetAsSeries(pdi, true);
   ArraySetAsSeries(mdi, true); ArraySetAsSeries(atr, true);
   if(CopyBuffer(hADX, 0, 0, need, adx) < need) return;   // ADX
   if(CopyBuffer(hADX, 1, 0, need, pdi) < need) return;   // +DI
   if(CopyBuffer(hADX, 2, 0, need, mdi) < need) return;   // -DI
   if(CopyBuffer(hATR, 0, 0, need, atr) < need) return;

   // Equity tracking (options 2 and 3), once per bar
   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   if(eq > eqPeak)
   {
      eqPeak = eq;
      if(!MQLInfoInteger(MQL_TESTER)) GlobalVariableSet(PeakGV(), eqPeak);
   }
   datetime today = TimeCurrent() - TimeCurrent() % 86400;
   if(today != dayStamp) { dayStamp = today; dayEq = eq; }

   ulong ticket;
   if(HasPosition(ticket)) ManagePosition(ticket, adx, pdi, mdi, atr);
   else GlobalVariablesDeleteAll(GVPrefix());   // clean up closed-position states

   if(HasPosition(ticket)) return;              // one position at a time
   if(!SessionOK()) return;
   if(InpMaxSpreadPts > 0 && SymbolInfoInteger(_Symbol, SYMBOL_SPREAD) > InpMaxSpreadPts) return;

   // Guard: opening forbidden by broker (close-only, disabled...) -> 1 message per day
   if(SymbolInfoInteger(_Symbol, SYMBOL_TRADE_MODE) != SYMBOL_TRADE_MODE_FULL)
   {
      static datetime warned = 0;
      if(TimeCurrent() - warned > 86400)
      {
         PrintFormat("Position opening forbidden on %s (trade mode = %d)", _Symbol, (int)SymbolInfoInteger(_Symbol, SYMBOL_TRADE_MODE));
         warned = TimeCurrent();
      }
      return;
   }

   // Option 6b: no new entry on the full-close bar
   if(InpUseUSFlat)
   {
      MqlDateTime tn; TimeToStruct(TimeCurrent(), tn);
      if(tn.hour == InpUSFlatHour) return;
   }

   // Option 3: daily loss cap
   if(InpUseDailyLoss && dayEq > 0 && eq < dayEq * (1.0 - InpDailyLossPct / 100.0)) return;

   // Option 5: volatility filter (fast ATR / slow ATR)
   if(InpUseVolFilter)
   {
      double aslow[];
      ArraySetAsSeries(aslow, true);
      if(CopyBuffer(hATRs, 0, 1, 1, aslow) < 1 || aslow[0] <= 0) return;
      if(atr[1] / aslow[0] < InpVolMinRatio) return;
   }

   // Condition A: momentum (ADX > threshold and rising for N closes)
   if(!(adx[1] > InpADXEntry)) return;
   for(int k = 1; k <= InpRiseBars; k++)
      if(!(adx[k] > adx[k + 1])) return;

   // Condition B: direction
   int dir = 0;
   if(pdi[1] > mdi[1] + InpDISpread)      dir = 1;
   else if(mdi[1] > pdi[1] + InpDISpread) dir = -1;
   if(dir == 0) return;

   double price = (dir == 1) ? SymbolInfoDouble(_Symbol, SYMBOL_ASK) : SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double dist  = InpSLATR * atr[1];
   double sl    = (dir == 1) ? price - dist : price + dist;
   double minStop = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point;
   if(dist <= 0 || dist < minStop) return;

   // Options 1 and 2: risk multiplier (they stack)
   double riskMult = 1.0;
   if(InpUseADXScale && adx[1] < InpADXScaleThr) riskMult *= InpADXScaleMult;
   if(InpUseEquityDD && eqPeak > 0 && eq < eqPeak * (1.0 - InpEqDDPct / 100.0)) riskMult *= InpEqDDMult;

   double lots = CalcLots(dist, riskMult);
   if(lots <= 0) return;
   ENUM_ORDER_TYPE ot = (dir == 1) ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
   if(!MarginOK(ot, lots, price)) { Print("Skip: insufficient margin"); return; }

   sl = NormalizeDouble(sl, _Digits);
   if(dir == 1) trade.Buy(lots, _Symbol, 0, sl, 0, "ADX_DMI");
   else         trade.Sell(lots, _Symbol, 0, sl, 0, "ADX_DMI");
}

//+------------------------------------------------------------------+
void ManagePosition(ulong ticket, const double &adx[], const double &pdi[], const double &mdi[], const double &atr[])
{
   if(!PositionSelectByTicket(ticket)) return;
   bool   isLong = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY);
   double open   = PositionGetDouble(POSITION_PRICE_OPEN);
   double sl     = PositionGetDouble(POSITION_SL);
   double vol    = PositionGetDouble(POSITION_VOLUME);
   ulong  id     = (ulong)PositionGetInteger(POSITION_IDENTIFIER);
   string gv     = GVName(id);

   // 1) Trend loss
   if(adx[1] < InpADXExit) { trade.PositionClose(ticket); return; }
   // 2) Direction flip
   if((isLong && pdi[1] < mdi[1]) || (!isLong && mdi[1] < pdi[1])) { trade.PositionClose(ticket); return; }

   // 3) Exhaustion: partial exit then Chandelier on the remainder
   bool exhausted = GlobalVariableCheck(gv);
   double c1 = iClose(_Symbol, _Period, 1);
   // Option 6b: full close at the chosen hour (OFF by default)
   MqlDateTime tm; TimeToStruct(TimeCurrent(), tm);
   if(InpUseUSFlat && tm.hour == InpUSFlatHour) { trade.PositionClose(ticket); return; }

   // Options 6 / 6c: break-even (before US session and/or any hour), only if the stop is
   // still on the wrong side of entry. If both are active, at the US hour take the lowest threshold.
   double beR = DBL_MAX;
   if(InpUseBEAll) beR = InpBEAllMinR;
   if(InpUseUSProtect && tm.hour == InpUSProtectHour) beR = MathMin(beR, InpUSProtectMinR);
   if(beR < DBL_MAX)
   {
      double Rinit = isLong ? (open - sl) : (sl - open);        // > 0 while the SL has not reached BE
      double gain  = isLong ? (c1 - open) : (open - c1);
      if(Rinit > 0 && gain >= beR * Rinit)
      {
         double msl = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point;
         double be  = NormalizeDouble(open + (isLong ? 1 : -1) * InpUSBEOffsetPts * _Point, _Digits);
         if(isLong  && be > sl && be < SymbolInfoDouble(_Symbol, SYMBOL_BID) - msl) trade.PositionModify(ticket, be, 0);
         if(!isLong && be < sl && be > SymbolInfoDouble(_Symbol, SYMBOL_ASK) + msl) trade.PositionModify(ticket, be, 0);
         if(!PositionSelectByTicket(ticket)) return;
         sl = PositionGetDouble(POSITION_SL);
      }
   }

   // Option 4: stagnation exit (before exhaustion, SL is still the initial stop)
   if(InpUseStagnation && !exhausted)
   {
      datetime opened = (datetime)PositionGetInteger(POSITION_TIME);
      double R = MathAbs(open - sl);
      double pr = isLong ? (c1 - open) : (open - c1);
      if(iBarShift(_Symbol, _Period, opened) >= InpStagBars && R > 0 && pr < InpStagR * R)
      { trade.PositionClose(ticket); return; }
   }

   if(!exhausted)
   {
      double profit = isLong ? (c1 - open) : (open - c1);
      bool adxFalling = true;
      for(int k = 1; k <= InpExhBars; k++)
         if(!(adx[k] < adx[k + 1])) { adxFalling = false; break; }

      if(profit > InpExhProfitATR * atr[1] && adxFalling)
      {
         double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
         double vmin = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
         double pv = MathFloor(vol * InpPartialPct / 100.0 / step) * step;
         if(pv >= vmin && (vol - pv) >= vmin) trade.PositionClosePartial(ticket, pv);
         // if only 1 contract (not divisible): no partial, Chandelier manages the whole position
         GlobalVariableSet(gv, 1);
         exhausted = true;
      }
   }

   // 4) Chandelier: highest/lowest CLOSE over N bars -/+ x ATR (SL never moves back)
   if(exhausted)
   {
      double cl[];
      ArraySetAsSeries(cl, true);
      if(CopyClose(_Symbol, _Period, 1, InpChandN, cl) < InpChandN) return;
      double minStop = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point;
      if(!PositionSelectByTicket(ticket)) return;
      sl = PositionGetDouble(POSITION_SL);
      if(isLong)
      {
         double ns = NormalizeDouble(cl[ArrayMaximum(cl, 0, InpChandN)] - InpChandATR * atr[1], _Digits);
         if(ns > sl && ns < SymbolInfoDouble(_Symbol, SYMBOL_BID) - minStop) trade.PositionModify(ticket, ns, 0);
      }
      else
      {
         double ns = NormalizeDouble(cl[ArrayMinimum(cl, 0, InpChandN)] + InpChandATR * atr[1], _Digits);
         if(ns < sl && ns > SymbolInfoDouble(_Symbol, SYMBOL_ASK) + minStop) trade.PositionModify(ticket, ns, 0);
      }
   }
}
//+------------------------------------------------------------------+

//+------------------------------------------------------------------+
//| Optimisation criterion (choose "Custom max" in the tester)       |
//| score = Sharpe x sqrt(nb trades) / (1 + equity DD % / 10)        |
//| Rejects: < 100 trades, profit <= 0, profit factor <= 1           |
//+------------------------------------------------------------------+
double OnTester()
{
   double trades = TesterStatistics(STAT_TRADES);
   double profit = TesterStatistics(STAT_PROFIT);
   double pf     = TesterStatistics(STAT_PROFIT_FACTOR);
   double sharpe = TesterStatistics(STAT_SHARPE_RATIO);
   double ddPct  = TesterStatistics(STAT_EQUITYDD_PERCENT);

   if(trades < 100 || profit <= 0 || pf <= 1.0 || sharpe <= 0) return 0.0;
   return sharpe * MathSqrt(trades) / (1.0 + ddPct / 10.0);
}
//+------------------------------------------------------------------+
