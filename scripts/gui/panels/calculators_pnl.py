import wx
import wx.lib.scrolledpanel as scrolled

from daily_light_integral import daily_light_integral, estimate_ppfd, lamp_height_cm


# Approximate PAR photon efficacy in µmol/J of electrical input. White LED
# presets use published fixture values or lumens/watt × spectral conversion.
# Warm and daylight reference fixtures: https://www.ledaquaristik.de/en/PRO2-LED-bar-SUNSET-3500K/022-0467
# https://www.ledaquaristik.de/en/PRO2-LED-bar-SKY-6500K/025-0467
# Neutral and cool white use 100 lm/W × 0.0143 and 117 lm/W × 0.0146.
# Spectral conversion: https://www.allthingslighting.org/photometry-and-photosynthesis/
# https://www.mea.lighting.philips.com/consumer/p/led-ledtube-em-mains-t8/8718699754877
# https://www.gelighting.com/led-lights/bulbs/ge-super-bright-led-utility-light-garage-and-shop-light-screw-medium-base
WHITE_LED_EFFICACY = {
    "Warm white (3500 K)": 1.40,
    "Neutral white (4000 K)": 1.43,
    "Cool white (5000 K)": 1.70,
    "Daylight (6500 K)": 1.50,
}

# Grow bulb reference: https://www.gelighting.com/led-lights/bulbs/medium-base/ge-grow-light-plants-br30-led-light-bulb-seeds-and-greens-16-ppf-1
# Grow LED panels: https://doi.org/10.1038/s41438-020-0283-7
# T5, CMH and HPS: https://doi.org/10.1371/journal.pone.0099010
LIGHT_EFFICACY = {
    "General-purpose white LED": None,
    "LED grow bulb": 1.70,
    "Full-spectrum LED grow panel": 2.50,
    "Red/blue LED grow panel": 3.00,
    "T5 fluorescent": 0.95,
    "Ceramic metal halide (CMH)": 1.46,
    "Single-ended HPS": 1.02,
    "Double-ended HPS": 1.68,
}


class ctrl_pnl(wx.Panel):
    def connect_to_pigrow(self):
        pass

    def updated_config(self):
        pass


class info_pnl(scrolled.ScrolledPanel):
    def __init__(self, parent):
        super().__init__(parent, style=wx.TAB_TRAVERSAL)
        fonts = parent.shared_data

        title = wx.StaticText(self, label="Daily Light Integral")
        title.SetFont(fonts.title_font)

        self.mode = wx.Choice(self, choices=["Enter canopy PPFD", "Estimate from wattage"])
        self.mode.SetSelection(1)
        self.height = wx.TextCtrl(self, value="30")
        self.height.SetToolTip("Measure from the light to the top of the plant canopy.")
        self.hours = wx.TextCtrl(self, value="16")
        common_grid = self.make_field_grid((
            ("Light input", self.mode),
            ("Lamp height above canopy (cm)", self.height),
            ("Lamp on time (hours per day)", self.hours),
        ))

        self.measured_ppfd = wx.TextCtrl(self)
        self.measured_ppfd.SetHint("e.g. 250")
        self.measured_ppfd.SetToolTip("Use the PPFD at canopy level. Average several readings for an area estimate.")
        self.measured_grid = self.make_field_grid((("Canopy PPFD (µmol/m²/s)", self.measured_ppfd),))

        self.watts = wx.TextCtrl(self, value="30")
        self.watts.SetToolTip("Use the fixture's actual electrical draw in watts.")
        self.light_type = wx.Choice(self, choices=list(LIGHT_EFFICACY))
        self.light_type.SetStringSelection("General-purpose white LED")
        self.colour_temperature = wx.Choice(self)
        self.white_temperature = "Cool white (5000 K)"
        self.efficacy = wx.StaticText(self)
        self.efficacy.SetToolTip("Photon output per watt of electricity. Actual fixture efficacy varies.")
        self.beam_angle = wx.TextCtrl(self, value="120")
        self.beam_angle.SetToolTip("Use the full beam angle from the fixture's specifications when available.")
        self.ppfd_per_watt = wx.StaticText(self)
        self.estimate_grid = self.make_field_grid((
            ("Electrical power (W)", self.watts),
            ("Light type", self.light_type),
            ("Colour temperature", self.colour_temperature),
            ("Preset photon efficacy", self.efficacy),
            ("Full beam angle (°)", self.beam_angle),
            ("Estimated PPFD per watt", self.ppfd_per_watt),
        ))

        self.dli = wx.StaticText(self)
        self.dli.SetFont(fonts.item_title_font)
        self.ppfd = wx.StaticText(self)
        self.error = wx.StaticText(self)
        self.estimate_note = wx.StaticText(self, label=(
            "The estimate spreads the lamp’s output evenly over a circular beam. "
            "For uneven coverage, enter an average from canopy readings or a fixture PPFD map."
        ))
        self.estimate_note.Wrap(self.FromDIP(455))

        main = wx.BoxSizer(wx.VERTICAL)
        margin = self.FromDIP(16)
        main.Add(title, 0, wx.ALL, margin)
        for grid in (common_grid, self.measured_grid, self.estimate_grid):
            main.Add(grid, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, margin)
        main.Add(self.dli, 0, wx.LEFT | wx.RIGHT | wx.TOP, margin)
        main.Add(self.ppfd, 0, wx.LEFT | wx.RIGHT | wx.TOP, margin)
        main.Add(self.error, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, margin)
        main.Add(self.estimate_note, 0, wx.ALL, margin)
        self.SetSizer(main)

        self.mode.Bind(wx.EVT_CHOICE, self.on_mode)
        self.light_type.Bind(wx.EVT_CHOICE, self.on_light_type)
        self.colour_temperature.Bind(wx.EVT_CHOICE, self.on_colour_temperature)
        for field in (self.height, self.hours, self.measured_ppfd, self.watts, self.beam_angle):
            field.Bind(wx.EVT_TEXT, self.update_result)
        self.on_light_type(None)
        self.on_mode(None)
        self.SetupScrolling(scroll_x=False)

    def make_field_grid(self, fields):
        grid = wx.FlexGridSizer(cols=2, vgap=self.FromDIP(8), hgap=self.FromDIP(12))
        grid.AddGrowableCol(1)
        for label, control in fields:
            grid.Add(wx.StaticText(self, label=label), 0, wx.ALIGN_CENTER_VERTICAL)
            grid.Add(control, 0, wx.EXPAND)
        return grid

    def on_mode(self, event):
        estimate = self.mode.GetSelection() == 1
        self.GetSizer().Show(self.measured_grid, not estimate)
        self.GetSizer().Show(self.estimate_grid, estimate)
        self.estimate_note.Show(estimate)
        self.update_result()

    def on_light_type(self, event):
        white_led = LIGHT_EFFICACY[self.light_type.GetStringSelection()] is None
        if white_led:
            self.colour_temperature.SetItems(list(WHITE_LED_EFFICACY))
            self.colour_temperature.SetStringSelection(self.white_temperature)
        else:
            self.colour_temperature.SetItems(["Fixture preset"])
            self.colour_temperature.SetSelection(0)
        self.colour_temperature.Enable(white_led)
        self.update_result()

    def on_colour_temperature(self, event):
        self.white_temperature = self.colour_temperature.GetStringSelection()
        self.update_result()

    def update_result(self, event=None):
        estimate = self.mode.GetSelection() == 1
        self.ppfd_per_watt.SetLabel("—")
        if estimate:
            efficacy = LIGHT_EFFICACY[self.light_type.GetStringSelection()]
            if efficacy is None:
                efficacy = WHITE_LED_EFFICACY[self.white_temperature]
            self.efficacy.SetLabel(f"{efficacy:.2f} µmol/J")

        try:
            height = lamp_height_cm(self.height.GetValue())
            hours = self.hours.GetValue()
            if estimate:
                beam_angle = self.beam_angle.GetValue()
                ppfd = estimate_ppfd(self.watts.GetValue(), efficacy, height, beam_angle)
                per_watt = estimate_ppfd(1, efficacy, height, beam_angle)
                self.ppfd_per_watt.SetLabel(f"{per_watt:.4g} µmol/m²/s per W")
            else:
                ppfd = self.measured_ppfd.GetValue()
            dli = daily_light_integral(ppfd, hours)
        except ValueError as error:
            self.dli.SetLabel("DLI  —")
            self.ppfd.SetLabel("")
            self.error.SetLabel(str(error))
        else:
            dli_label = "Estimated DLI" if estimate else "DLI"
            ppfd_label = "Estimated mean PPFD" if estimate else "Canopy PPFD"
            self.dli.SetLabel(f"{dli_label}  {dli:.4g} mol/m²/day")
            self.ppfd.SetLabel(f"{ppfd_label} at {height:.4g} cm  {float(ppfd):.4g} µmol/m²/s")
            self.error.SetLabel("")

        self.error.Show(bool(self.error.GetLabel()))
        self.ppfd.Show(bool(self.ppfd.GetLabel()))
        self.Layout()
        self.FitInside()
