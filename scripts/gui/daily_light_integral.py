"""Daily light integral and lamp footprint calculations without GUI dependencies."""

import math


def _finite_number(value, label):
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f"Enter a finite number for {label}.") from None
    if not math.isfinite(number):
        raise ValueError(f"Enter a finite number for {label}.")
    return number


def lamp_height_cm(value):
    """Validate the light-to-canopy distance in centimetres."""
    height = _finite_number(value, "lamp height")
    if height <= 0:
        raise ValueError("Lamp height must be greater than zero.")
    return height


def daily_light_integral(ppfd, hours):
    """Convert constant PPFD (µmol/m²/s) and hours per day to mol/m²/day."""
    ppfd = _finite_number(ppfd, "PPFD")
    hours = _finite_number(hours, "hours per day")
    if ppfd < 0:
        raise ValueError("PPFD must be zero or greater.")
    if not 0 <= hours <= 24:
        raise ValueError("Hours per day must be between 0 and 24.")

    # Scale the larger term first to avoid overflow or premature underflow.
    dli = max(ppfd, hours) * 0.0036 * min(ppfd, hours)
    if ppfd > 0 and hours > 0 and dli == 0:
        raise ValueError("The calculated DLI is too small to represent.")
    return dli


def estimate_ppfd(watts, efficacy, height_cm, beam_angle_degrees):
    """Estimate average PPFD over the lamp's circular beam footprint.

    Efficacy is in µmol/J of electrical input. The model spreads all
    emitted photons evenly within the full beam angle; fixture shape,
    uneven beam intensity and reflections are outside the model.
    """
    watts = _finite_number(watts, "lamp watts")
    efficacy = _finite_number(efficacy, "photon efficacy")
    height_cm = lamp_height_cm(height_cm)
    beam_angle_degrees = _finite_number(beam_angle_degrees, "beam angle")
    if watts < 0:
        raise ValueError("Lamp watts must be zero or greater.")
    if efficacy <= 0:
        raise ValueError("Photon efficacy must be greater than zero.")
    if not 0 < beam_angle_degrees < 180:
        raise ValueError("Beam angle must be greater than 0° and less than 180°.")

    half_angle = math.radians(beam_angle_degrees / 2)
    radius = height_cm / 100 * math.tan(half_angle)
    area = math.pi * radius * radius
    if area == 0 or not math.isfinite(area):
        raise ValueError("Lamp height and beam angle produce an out-of-range footprint.")

    ppfd = watts * efficacy / area
    if not math.isfinite(ppfd) or (watts > 0 and ppfd == 0):
        raise ValueError("The estimated PPFD is outside the supported range.")
    return ppfd
