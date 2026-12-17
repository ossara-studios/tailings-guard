bool tripped;

void Pump(NxtControl.GuiFramework.Ellipse body, NxtControl.GuiFramework.Label word, bool run, bool available)
{
	body.Brush = new NxtControl.Drawing.Brush(available ? (run ? TsfUi.Rgb(120, 120, 114) : TsfUi.Rgb(235, 235, 230)) : TsfUi.Orange);
	TsfUi.Chip(word, available ? 0 : 2, available ? (run ? "RUN" : "STOP") : "◆ NOT AVAILABLE");
}

void State(NxtControl.GuiFramework.Label word, bool fault, string text)
{
	if (fault) TsfUi.Chip(word, 2, "◆ " + text);
	else TsfUi.Chip(word, 0);
}

void Show(UPDEventArgs e)
{
	double a2 = N(e.Alarms2);
	clock.Text = TsfUi.Clock(N(e.SimTime));
	stage.Text = "Stage: " + TsfUi.Pick(TsfUi.Stage, N(e.Phase));
	Pump(pump1, pumpWord1, B(e.Run1), B(e.Avail1));
	Pump(pump2, pumpWord2, B(e.Run2), B(e.Avail2));
	Pump(pump3, pumpWord3, B(e.Run3), B(e.Avail3));
	tripped = B(e.Overpressure);
	if (tripped) TsfUi.Chip(stationState, 2, "◆ TRIPPED: HIGH PRESSURE");
	else State(stationState, B(e.PumpFault), "PUMP FAULT");
	flow.Text = TsfUi.Num(N(e.QPump), "0.00");
	setpoint.Text = TsfUi.Num(N(e.QSet), "0.00");
	pressure.Text = TsfUi.Num(N(e.PDisch), "0");

	double tank = N(e.TankFrac);
	tankValue.Text = TsfUi.Num(tank * 100.0, "0") + " %";
	double h = TsfUi.Bad(tank) ? 0 : Math.Max(0.0, Math.Min(1.0, tank)) * @TKH@;
	tankFill.Bounds = new NxtControl.Drawing.RectF(@TKX@F, (float)(@TKB@ - h), @TKW@F, (float)Math.Max(h, 0.1));
	demand.Text = TsfUi.Num(N(e.Demand), "0.00");
	makeupFlow.Text = TsfUi.Num(N(e.QMakeup), "0.00");
	makeupPos.Text = TsfUi.Num(N(e.MakeupPos) * 100.0, "0");
	contingency.Text = TsfUi.Num(N(e.CPFrac) * 100.0, "0");
	State(contingencyState, TsfUi.Bit(N(e.Alarms1), @BIT_CP@), "FILLING UP");

	TsfUi.Chip(spigot1, 0, B(e.Spig1) ? "OPEN" : "CLOSED");
	TsfUi.Chip(spigot2, 0, B(e.Spig2) ? "OPEN" : "CLOSED");
	TsfUi.Chip(spigot3, 0, B(e.Spig3) ? "OPEN" : "CLOSED");
	TsfUi.Chip(spigot4, 0, B(e.Spig4) ? "OPEN" : "CLOSED");
	State(spigotState, TsfUi.Bit(a2, @BIT_SPIGOT@), "BLOCKED");
	decantPos.Text = TsfUi.Num(N(e.DecPos) * 100.0, "0");
	decantFlow.Text = TsfUi.Num(N(e.QDec), "0.00");
	State(decantState, TsfUi.Bit(a2, @BIT_DECANT@), "BLOCKED");
	treatFlow.Text = TsfUi.Num(N(e.QTreat), "0.000");
	TsfUi.Chip(sump1, 0, B(e.SumpRun1) ? "RUN" : "STOP");
	TsfUi.Chip(sump2, 0, B(e.SumpRun2) ? "RUN" : "STOP");
	sumpFlow.Text = TsfUi.Num(N(e.QSump) * 1000.0, "0.0");
	State(sumpState, TsfUi.Bit(a2, @BIT_SUMP@), "PUMP FAULT");
}

void ShowLive(bool live) { TsfUi.Button(resetButton, live && tripped); }

void ResetButtonClick(object sender, EventArgs e)
{
	note.Text = FireEvent_CMD(false, false, false, false, true) ? "Sent: reset. The controller takes it on its next step."
		: "NOT SENT: no connection to the controller.";
}
