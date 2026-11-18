"""Catalogue rules: what is kept as a company product, what is left out, and why.

Each case is a real pattern found when the first catalogue draft was audited.
"""

import pytest

from tone_signal.catalogue import brand_in_title, classify

EXCLUDE = {"amazon renewed", "streamlabs®", "logitec"}


def decide(store, title, brand=None):
    return classify({"store": store, "brand": store if brand is None else brand, "title": title}, EXCLUDE)


@pytest.mark.parametrize(
    "store, title, brand, expected",
    [
        ("Logitech", "Logitech MX Master 3 Advanced Wireless Mouse", None, "Logitech"),
        ("Logitech", "K750 Thin Solar Wireless Keyboard", None, "Logitech"),            # no brand in title
        ("Logitech", "Logitech G502 HERO High Performance Gaming Mouse", None, "Logitech G"),
        ("Logitech G", "Logitech MX Keys Advanced Wireless Illuminated Keyboard", None, "Logitech"),
        ("Jaybird", "Logitech Cordless TrackMan Wheel", "Logitech", "Logitech"),        # wrong store in the data
        ("Logitech", "Ultimate Ears BOOM 3 Portable Bluetooth Speaker", None, "Ultimate Ears"),
        ("Ultimate Ears", "UE ROLL Wireless Mobile Bluetooth Speaker - Reef", None, "Ultimate Ears"),
        ("Jaybird", "Jaybird X3 Sport Bluetooth Headset", None, "Jaybird"),
        ("Blue", "Blue Yeti USB Microphone (Cool Gray) Bundle with Knox Gear Boom Arm", None, "Blue Microphones"),
        ("Logitech for Creators", "Blue Yeti USB Mic for Recording & Streaming", None, "Blue Microphones"),
        ("Blue Microphones", "Blue Baby Bottle SL XLR Cardioid Condenser Microphone", None, "Blue Microphones"),
        ("ASTRO Gaming", "ASTRO Gaming A50 Wireless Headset + Base Station", None, "ASTRO Gaming"),
        ("Mevo", "Mevo Plus - The Live Event Camera", None, "Mevo"),
        ("Mad Catz", "Saitek Pro Flight X-55 Rhino H.O.T.A.S.", "Mad Catz", "Saitek"),  # pre-2016 owner's store
    ],
)
def test_genuine_products_are_kept_with_the_brand_named_in_the_title(store, title, brand, expected):
    assert decide(store, title, brand) == (expected, "")


@pytest.mark.parametrize(
    "store, title, brand, reason_starts",
    [
        ("Amazon Renewed", "Logitech K400 Wireless Touch Keyboard (Renewed)", "Logitech", "renewed"),
        ("Logitech", "Harmony 676 Remote Refurb", None, "renewed"),
        ("Hermitshell", "Hermitshell Hard Travel Case for Logitech MX Master 3", None, "third-party accessory made"),
        ("Logitech", "Khanka Hard Case for Logitech MX Anywhere 2S", None, "third-party accessory filed"),
        ("Logitech", "Creative Labs Live! Cam Optia Pro 1.3MP Webcam", None, "company store name"),
        ("Saitek", "Digital Concepts Battery for Sony NPFP50", None, "company store name"),
        ("Ultimate Ears", "V-stand Keyboard, Dj Equipment and Console Stand", "Ultimate", "company store name"),
        ("Blue", "Blue Tiger Elite LIGHT PINK Bluetooth Wireless Headset", None, "company store name"),
        ("Saitek", "Saitek Cyborg V.5 Gaming Surface", None, "Mad Catz product line"),
        ("TechShop", "Logitech M185 Wireless Mouse", "TechShop", "title mentions the company"),
        ("SZJMSR", "Wireless Mouse", "Logitech", "brand field names the company"),
    ],
)
def test_lookalikes_are_left_out_with_a_reason(store, title, brand, reason_starts):
    kept, reason = decide(store, title, brand)
    assert kept is None
    assert reason.startswith(reason_starts), reason


def test_unrelated_products_are_dropped_quietly():
    assert decide("Astromania", "Astromania 1.25 inch Telescope Eyepiece") == (None, "unrelated product")


def test_ue_needs_a_word_boundary_so_blue_does_not_match():
    assert brand_in_title("Blue Rechargeable Cable") is None
    assert brand_in_title("UE Boom 2 Wireless Speaker") == "Ultimate Ears"
