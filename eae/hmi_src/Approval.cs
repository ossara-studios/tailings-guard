bool pending, stagePending;

void Show(UPDEventArgs e)
{
	double now = N(e.SimTime), a1 = N(e.Alarms1);
	clock.Text = TsfUi.Clock(now);
	stage.Text = "Stage: " + TsfUi.Pick(TsfUi.Stage, N(e.Phase));
	pending = B(e.Pending) && TsfUi.Bit(a1, @BIT_PENDING@);
	stagePending = B(e.StagePending);

	if (pending) TsfUi.Chip(flowState, 2, "◆ WAITING FOR YOU");
	else if (TsfUi.Bit(a1, @BIT_REJECTED@)) TsfUi.Chip(flowState, 1, "▲ REJECTED");
	else if (B(e.Approved)) TsfUi.Chip(flowState, 0, "● APPROVED");
	else TsfUi.Chip(flowState, 0, "● NOTHING TO APPROVE");
	flowText.Text = pending ? "The planner asks to pump more than the plant needs, to make room in the pond."
		: "The planner asks here before it pumps much more than the plant needs.";
	recFlow.Text = TsfUi.Num(N(e.RecQ), "0.00");
	demand.Text = TsfUi.Num(N(e.Demand), "0.00");
	pumping.Text = TsfUi.Num(N(e.QPump), "0.00");
	level.Text = TsfUi.Num(N(e.Level), "0.00");
	recLevel.Text = TsfUi.Num(N(e.RecP90), "0.00");
	recRain.Text = TsfUi.Num(N(e.RecRain72), "0");
	asked.Text = B(e.Pending) || B(e.Approved) ? "Asked on " + TsfUi.Clock(N(e.PromptT)) : "";

	if (stagePending) TsfUi.Chip(stageState, 2, "◆ WAITING FOR YOU");
	else TsfUi.Chip(stageState, 0, "● NO CHANGE ASKED");
	stageNow.Text = TsfUi.Pick(TsfUi.Stage, N(e.Phase));
	stageNext.Text = stagePending ? TsfUi.Pick(TsfUi.Stage, N(e.PhaseAsked)) : "---";

	double score = N(e.InspScore), band = N(e.InspBand), due = N(e.InspDueT) - now;
	scoreValue.Text = TsfUi.Num(score, "0");
	double w = TsfUi.Bad(score) ? 0 : Math.Max(0.0, Math.Min(100.0, score)) / 100.0 * @SCW@;
	scoreFill.Bounds = new NxtControl.Drawing.RectF(@SCX@F, @SCY@F, (float)Math.Max(w, 0.1), @SCH@F);
	int b = TsfUi.Bad(band) ? -1 : Math.Max(0, Math.Min(3, (int)Math.Round(band)));
	TsfUi.Chip(bandChip, b, b < 0 ? "---" : TsfUi.StatusWord[b].Substring(0, 2) + TsfUi.Band[b]);
	scoreFill.Brush = new NxtControl.Drawing.Brush(b == 3 ? TsfUi.Red : b == 2 ? TsfUi.Orange : b == 1 ? TsfUi.Yellow : TsfUi.Water);
	if (B(e.InspOverdue)) TsfUi.Chip(dueState, 3, "■ OVERDUE");
	else if (B(e.InspDue)) TsfUi.Chip(dueState, 2, "◆ DUE NOW");
	else TsfUi.Chip(dueState, 0, "● ON TIME");
	dueIn.Text = TsfUi.Bad(due) ? "---" : due <= 0 ? "now" : due < 172800.0 ? TsfUi.Num(due / 3600.0, "0.0") + " hours"
		: TsfUi.Num(due / 86400.0, "0.0") + " days";
}

void ShowLive(bool live)
{
	TsfUi.Button(approveButton, live && pending);
	TsfUi.Button(rejectButton, live && pending);
	TsfUi.Button(confirmButton, live && stagePending);
	TsfUi.Button(inspectedButton, live);
}

void Press(string what, bool approve, bool reject, bool confirm, bool inspected)
{
	bool ok = FireEvent_CMD(approve, reject, confirm, inspected, false);
	note.Text = ok ? "Sent: " + what + ". The controller takes it on its next step." : "NOT SENT: no connection to the controller.";
}

void ApproveButtonClick(object sender, EventArgs e) { Press("Approve", true, false, false, false); }
void RejectButtonClick(object sender, EventArgs e) { Press("Reject", false, true, false, false); }
void ConfirmButtonClick(object sender, EventArgs e) { Press("Confirm stage", false, false, true, false); }
void InspectedButtonClick(object sender, EventArgs e) { Press("Inspection done", false, false, false, true); }
