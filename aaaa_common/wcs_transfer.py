"""
Copy the plate solution (WCS, optionally with SIP) of a solved reference frame into an image of the
same geometry, e.g. a stack registered on that frame with reference framing, no drizzle and no crop.

Shared by WWWW and the standalone script scripts/copy_ref_wcs.py.
"""

from __future__ import annotations

import os
import re

from aaaa_common.i18n import _

# every WCS keyword (linear part, projection parameters, SIP)
WCS_KEY = re.compile(
    r"^(WCSAXES|CTYPE\d|CUNIT\d|CRVAL\d|CRPIX\d|CDELT\d|CROTA\d|CD\d_\d|PC\d_\d|"
    r"PV\d_\d+|LONPOLE|LATPOLE|RADESYS|EQUINOX|"
    r"A_ORDER|B_ORDER|AP_ORDER|BP_ORDER|A_DMAX|B_DMAX|"
    r"A_\d+_\d+|B_\d+_\d+|AP_\d+_\d+|BP_\d+_\d+|PLTSOLVD)$"
)
# only the SIP distortion terms
SIP_KEY = re.compile(r"^(A_ORDER|B_ORDER|AP_ORDER|BP_ORDER|A_DMAX|B_DMAX|A_\d+_\d+|B_\d+_\d+|AP_\d+_\d+|BP_\d+_\d+)$")


def has_wcs(header):
    return "CTYPE1" in header and "CRVAL1" in header


def wcs_cards(header, include_sip=True):
    """WCS cards of a header as (keyword, value, comment). Without SIP the projection is plain TAN."""
    out = []
    for card in header.cards:
        k = card.keyword
        if not WCS_KEY.match(k):
            continue
        if not include_sip and SIP_KEY.match(k):
            continue
        value = card.value
        if not include_sip and k.startswith("CTYPE") and isinstance(value, str) and value.endswith("-SIP"):
            value = value[:-4]
        out.append((k, value, card.comment))
    return out


def copy_wcs(ref_path, dst_path, include_sip=False):
    """
    Write the WCS of ref_path into dst_path (in place). Old WCS keywords in the target are removed first.
    Raises ValueError if the reference is not solved or the geometry differs.
    -> dict(n=number of keywords, sip=whether SIP terms were copied)
    """
    from astropy.io import fits

    rh = fits.getheader(ref_path)
    if not has_wcs(rh):
        raise ValueError(_("{f} ist nicht gelöst (keine WCS).", f=os.path.basename(ref_path)))
    with fits.open(dst_path, mode="update") as hdul:
        dh = hdul[0].header
        for k in ("NAXIS1", "NAXIS2"):
            if rh.get(k) != dh.get(k):
                raise ValueError(_("Größe passt nicht ({k}: Referenz {a}, Ziel {b}). Framing, Crop oder "
                                   "Drizzle haben die Geometrie verändert.", k=k, a=rh.get(k), b=dh.get(k)))
        if rh.get("ROWORDER", "BOTTOM-UP") != dh.get("ROWORDER", "BOTTOM-UP"):
            raise ValueError(_("ROWORDER unterschiedlich – wurde der Stack gespiegelt?"))
        for k in [k for k in dh.keys() if WCS_KEY.match(k)]:
            del dh[k]
        cards = wcs_cards(rh, include_sip)
        for k, value, comment in cards:
            dh[k] = (value, comment)
        dh["HISTORY"] = f"WCS copied from {os.path.basename(ref_path)}"
        hdul.flush()
    return dict(n=len(cards), sip=include_sip and any(SIP_KEY.match(k) for k, _v, _c in cards))
