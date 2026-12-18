/// <summary>Shared look of the TailingsGuard screens: words, shapes and colours of a status. No control logic here.</summary>
public class TsfUi
{
	public const double StaleSeconds = 5.0;      // no new simulated time for this long = not updating

	public static readonly NxtControl.Drawing.Color Ink = Rgb(38, 38, 38);
	public static readonly NxtControl.Drawing.Color Grey = Rgb(220, 220, 216);
	public static readonly NxtControl.Drawing.Color Water = Rgb(167, 182, 198);
	public static readonly NxtControl.Drawing.Color Yellow = Rgb(250, 178, 25);
	public static readonly NxtControl.Drawing.Color Orange = Rgb(236, 131, 90);
	public static readonly NxtControl.Drawing.Color Red = Rgb(208, 59, 59);
	public static readonly NxtControl.Drawing.Color White = Rgb(255, 255, 255);

	public static readonly string[] StatusWord = new string[] { "● NORMAL", "▲ WATCH", "◆ ACT", "■ URGENT" };
	public static readonly string[] Stage = new string[] { "Operation", "Care and maintenance", "Closure", "Post-closure" };
	public static readonly string[] Band = new string[] { "GREEN", "YELLOW", "ORANGE", "RED" };
	public static readonly string[] Mode = new string[] { @MODES@ };

	// plain words of the alarm bits: severity (1 watch, 2 act, 3 urgent) and text
	static readonly int[] Severity1 = new int[] { @SEV1@ };
	static readonly string[] Alarm1 = new string[] {
@ALARMS1@ };
	static readonly int[] Severity2 = new int[] { @SEV2@ };
	static readonly string[] Alarm2 = new string[] {
@ALARMS2@ };

	public static NxtControl.Drawing.Color Rgb(int r, int g, int b)
	{
		return new NxtControl.Drawing.Color((byte)r, (byte)g, (byte)b);
	}

	public static bool Bad(double v) { return double.IsNaN(v) || double.IsInfinity(v); }

	public static string Num(double v, string format)
	{
		return Bad(v) ? "---" : v.ToString(format, System.Globalization.CultureInfo.InvariantCulture);
	}

	public static string Pick(string[] words, double v)
	{
		if (Bad(v)) return "---";
		int i = (int)System.Math.Round(v);
		return i >= 0 && i < words.Length ? words[i] : "code " + i;
	}

	public static string Clock(double seconds)
	{
		if (Bad(seconds) || seconds < 0) return "Day ---";
		System.TimeSpan t = System.TimeSpan.FromSeconds(seconds);
		return string.Format("Day {0}  {1:00}:{2:00}", (int)t.TotalDays, t.Hours, t.Minutes);
	}

	public static bool Bit(double word, int bit)
	{
		return !Bad(word) && word >= 0 && (((long)word >> bit) & 1L) == 1L;
	}

	/// <summary>Two bits of the status word: 0 normal, 1 watch, 2 act, 3 urgent, -1 no value.</summary>
	public static int Status(double word, int tile)
	{
		return Bad(word) || word < 0 ? -1 : (int)(((long)word >> (2 * tile)) & 3L);
	}

	public static void Chip(NxtControl.GuiFramework.Label label, int status, string text)
	{
		label.Text = text;
		label.Brush = new NxtControl.Drawing.Brush(status == 3 ? Red : status == 2 ? Orange : status == 1 ? Yellow : Grey);
		label.TextColor = status == 3 ? White : Ink;
	}

	public static void Chip(NxtControl.GuiFramework.Label label, int status)
	{
		Chip(label, status, status < 0 ? "---" : StatusWord[status]);
	}

	public static void Button(NxtControl.GuiFramework.DrawnButton button, bool usable)
	{
		button.Visible = usable;
		button.Enabled = usable;
	}

	/// <summary>Active alarms, most urgent first: severity and text.</summary>
	public static System.Collections.Generic.List<System.Collections.Generic.KeyValuePair<int, string>> Alarms(double word1, double word2)
	{
		System.Collections.Generic.List<System.Collections.Generic.KeyValuePair<int, string>> all =
			new System.Collections.Generic.List<System.Collections.Generic.KeyValuePair<int, string>>();
		for (int s = 3; s >= 1; s--)
		{
			for (int i = 0; i < Alarm1.Length; i++)
				if (Severity1[i] == s && Bit(word1, i)) all.Add(new System.Collections.Generic.KeyValuePair<int, string>(s, Alarm1[i]));
			for (int i = 0; i < Alarm2.Length; i++)
				if (Severity2[i] == s && Bit(word2, i)) all.Add(new System.Collections.Generic.KeyValuePair<int, string>(s, Alarm2[i]));
		}
		return all;
	}
}

/// <summary>Is the simulated time still moving? The controller repeats its last values when the model stops, so a
/// screen full of good numbers can be old. This says so.</summary>
public class TsfFresh
{
	double simTime = double.NaN;
	System.DateTime changed = System.DateTime.MinValue;

	public bool Done;

	public void Update(double t, bool done)
	{
		if (!TsfUi.Bad(t) && t != simTime)
		{
			simTime = t;
			changed = System.DateTime.UtcNow;
		}
		Done = done;
	}

	public bool Stale { get { return (System.DateTime.UtcNow - changed).TotalSeconds > TsfUi.StaleSeconds; } }

	/// <summary>Writes the banner. Returns true while the values are live.</summary>
	public bool Show(NxtControl.GuiFramework.Label banner)
	{
		banner.Visible = Stale;
		if (!Stale) return true;
		if (Done)
			TsfUi.Chip(banner, 0, "● RUN FINISHED: these are the last values of the data list");
		else if (changed == System.DateTime.MinValue)
			TsfUi.Chip(banner, 3, "■ NO DATA: waiting for the controller and the model");
		else
			TsfUi.Chip(banner, 3, "■ NO DATA: the controller or the model is not updating. These values are OLD");
		return false;
	}
}
