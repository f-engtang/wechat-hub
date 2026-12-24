from enum import IntFlag

import comtypes.gen._00020430_0000_0000_C000_000000000046_0_2_0 as __wrapper_module__
from comtypes.gen._00020430_0000_0000_C000_000000000046_0_2_0 import (
    OLE_YPOS_CONTAINER, CoClass, OLE_ENABLEDEFAULTBOOL, Unchecked,
    typelib_path, DISPPROPERTY, FONTSIZE, Checked, COMMETHOD, HRESULT,
    VARIANT_BOOL, OLE_CANCELBOOL, IPicture, Default, VgaColor,
    IUnknown, Library, StdFont, IFontEventsDisp, Gray, OLE_COLOR,
    Font, OLE_YPOS_HIMETRIC, OLE_XSIZE_CONTAINER, _lcid,
    OLE_OPTEXCLUSIVE, Picture, OLE_YSIZE_PIXELS, FONTITALIC,
    OLE_XPOS_HIMETRIC, OLE_XSIZE_HIMETRIC, OLE_YSIZE_HIMETRIC, IFont,
    IEnumVARIANT, OLE_YPOS_PIXELS, FONTSTRIKETHROUGH, IDispatch,
    FONTBOLD, BSTR, dispid, IPictureDisp, Monochrome, GUID,
    FONTUNDERSCORE, OLE_XPOS_CONTAINER, FontEvents, Color,
    OLE_YSIZE_CONTAINER, _check_version, OLE_XSIZE_PIXELS, DISPMETHOD,
    EXCEPINFO, FONTNAME, IFontDisp, StdPicture, OLE_HANDLE,
    DISPPARAMS, OLE_XPOS_PIXELS
)


class OLE_TRISTATE(IntFlag):
    Unchecked = 0
    Checked = 1
    Gray = 2


class LoadPictureConstants(IntFlag):
    Default = 0
    Monochrome = 1
    VgaColor = 2
    Color = 4


__all__ = [
    'OLE_YPOS_CONTAINER', 'OLE_YPOS_HIMETRIC', 'Gray',
    'OLE_ENABLEDEFAULTBOOL', 'Unchecked', 'typelib_path',
    'OLE_XSIZE_CONTAINER', 'FONTSIZE', 'Checked', 'OLE_OPTEXCLUSIVE',
    'Picture', 'LoadPictureConstants', 'OLE_YSIZE_PIXELS',
    'FONTITALIC', 'OLE_CANCELBOOL', 'OLE_XPOS_HIMETRIC',
    'OLE_YSIZE_HIMETRIC', 'IFont', 'IPicture', 'OLE_YPOS_PIXELS',
    'FONTSTRIKETHROUGH', 'Default', 'VgaColor', 'FONTBOLD',
    'OLE_TRISTATE', 'IPictureDisp', 'Monochrome', 'OLE_HANDLE',
    'FONTUNDERSCORE', 'OLE_XPOS_CONTAINER', 'FontEvents', 'Color',
    'Library', 'OLE_YSIZE_CONTAINER', 'OLE_XSIZE_PIXELS', 'StdFont',
    'FONTNAME', 'IFontDisp', 'IFontEventsDisp', 'StdPicture',
    'OLE_XSIZE_HIMETRIC', 'OLE_XPOS_PIXELS', 'OLE_COLOR', 'Font'
]

