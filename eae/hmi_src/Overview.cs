void Show(UPDEventArgs e)
{
	double level = N(e.Level), status = N(e.StatusWord), ru = N(e.Ru), mode = N(e.DisplayMode);
	bool hh = B(e.HighHigh), red = B(e.Red), amber = B(e.Amber);
	clock.Text = TsfUi.Clock(N(e.SimTime));
	stage.Text = "Stage: " + TsfUi.Pick(TsfUi.Stage, N(e.Phase));
	TsfUi.Chip(overall, TsfUi.Status(status, 6));
	TsfUi.Chip(modeWord, mode == 4 ? 3 : mode == 3 ? 2 : mode == 2 ? 1 : 0, TsfUi.Pick(TsfUi.Mode, mode));

	levelValue.Text = TsfUi.Num(level, "0.00");
	double top = TsfUi.Bad(level) ? 0 : Math.Max(0.0, Math.Min(@CREST@, level)) * @PXM@;
	levelFill.Bounds = new NxtControl.Drawing.RectF(@BARX@F, (float)(@BARB@ - top), @BARW@F, (float)Math.Max(top, 0.1));
	levelFill.Brush = new NxtControl.Drawing.Brush(hh ? TsfUi.Red : TsfUi.Water);
	if (B(e.LevelLost)) TsfUi.Chip(levelState, 3, "■ LEVEL SIGNAL LOST");
	else if (hh) TsfUi.Chip(levelState, 3, "■ VERY HIGH: TRIP");
	else if (TsfUi.Bit(N(e.Alarms2), @BIT_MOL@)) TsfUi.Chip(levelState, 1, "▲ ABOVE MAX OPERATING");
	else TsfUi.Chip(levelState, 0);
	levelMol.Text = TsfUi.Num(N(e.Mol), "0.00");
	levelMargin.Text = TsfUi.Num(N(e.Margin), "0.00");

	ruValue.Text = TsfUi.Num(ru, "0.00");
	double w = TsfUi.Bad(ru) ? 0 : Math.Max(0.0, Math.Min(@RUMAX@, ru)) / @RUMAX@ * @RUW@;
	ruFill.Bounds = new NxtControl.Drawing.RectF(@RUX@F, @RUY@F, (float)Math.Max(w, 0.1), @RUH@F);
	ruFill.Brush = new NxtControl.Drawing.Brush(red ? TsfUi.Red : amber ? TsfUi.Orange : TsfUi.Water);
	if (red) TsfUi.Chip(ruState, 3, "■ RED: URGENT");
	else if (amber) TsfUi.Chip(ruState, 2, "◆ AMBER: ACT");
	else TsfUi.Chip(ruState, 0);

	rain.Text = TsfUi.Num(N(e.Rain), "0.0");
	pumping.Text = TsfUi.Num(N(e.QPump), "0.00");
	setpoint.Text = TsfUi.Num(N(e.QSet), "0.00");
	demand.Text = TsfUi.Num(N(e.Demand), "0.00");
	decant.Text = TsfUi.Num(N(e.QDec), "0.00");
	beach.Text = TsfUi.Num(N(e.Beach), "0");

	recFlow.Text = TsfUi.Num(N(e.RecQ), "0.00");
	recLevel.Text = TsfUi.Num(N(e.RecP90), "0.00");
	recRain.Text = TsfUi.Num(N(e.RecRain72), "0");
	double a1 = N(e.Alarms1);
	if (B(e.StagePending)) TsfUi.Chip(planState, 2, "◆ STAGE CHANGE: OPEN APPROVAL");
	else if (TsfUi.Bit(a1, @BIT_PENDING@)) TsfUi.Chip(planState, 2, "◆ WAITS FOR YOU: OPEN APPROVAL");
	else if (TsfUi.Bit(a1, @BIT_REJECTED@)) TsfUi.Chip(planState, 1, "▲ EXTRA PUMPING REJECTED");
	else if (TsfUi.Bit(a1, @BIT_STALE@)) TsfUi.Chip(planState, 1, "▲ PLANNER NOT ANSWERING");
	else if (B(e.Approved)) TsfUi.Chip(planState, 0, "● APPROVED BY OPERATOR");
	else TsfUi.Chip(planState, 0, "● NO APPROVAL NEEDED");

	NxtControl.GuiFramework.Label[] tiles = new NxtControl.GuiFramework.Label[] { tile0, tile1, tile2, tile3, tile4, tile5 };
	for (int i = 0; i < tiles.Length; i++)
		TsfUi.Chip(tiles[i], TsfUi.Status(status, i));

	System.Collections.Generic.List<System.Collections.Generic.KeyValuePair<int, string>> on = TsfUi.Alarms(a1, N(e.Alarms2));
	NxtControl.GuiFramework.Label[] rows = new NxtControl.GuiFramework.Label[] { @ALARMROWS@ };
	alarmTitle.Text = on.Count == 0 ? "Active alarms: none" : "Active alarms (" + on.Count + ")";
	for (int i = 0; i < rows.Length; i++)
	{
		rows[i].Visible = i < on.Count;
		if (i >= on.Count) continue;
		bool more = i == rows.Length - 1 && on.Count > rows.Length;
		TsfUi.Chip(rows[i], on[i].Key, more ? "and " + (on.Count - i) + " more alarms"
			: TsfUi.StatusWord[on[i].Key].Substring(0, 2) + on[i].Value);
	}
}

void ShowLive(bool live) { }
