"""A real editable PowerPoint file from local student slides, without extra dependencies."""

import io
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

P = "http://schemas.openxmlformats.org/presentationml/2006/main"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
GROUP = '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
COLOURS = 'accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" bg1="lt1" bg2="lt2" folHlink="folHlink" hlink="hlink" tx1="dk1" tx2="dk2"'


def relationships(rows):
    return (
        XML
        + f'<Relationships xmlns="{PKG}">'
        + "".join(
            f'<Relationship Id="{identity}" Type="{R}/{kind}" Target="{target}"/>'
            for identity, kind, target in rows
        )
        + "</Relationships>"
    )


def text_shape(identity, text, *, title=False, footer=False):
    x, y, width, height = (
        (680000, 550000, 10800000, 1000000) if title else (680000, 1750000, 10800000, 4300000)
    )
    if footer:
        x, y, width, height = 680000, 6330000, 10800000, 280000
    size = 1200 if footer else 3600 if title else 2100
    colour = "6B7280" if footer else "142333"
    paragraphs = []
    for line in str(text).splitlines() or [""]:
        paragraphs.append(
            f'<a:p><a:r><a:rPr lang="en-GB" sz="{size}" b="{int(title)}"><a:solidFill><a:srgbClr val="{colour}"/></a:solidFill><a:latin typeface="Aptos"/></a:rPr><a:t>{escape(line)}</a:t></a:r><a:endParaRPr lang="en-GB" sz="{size}"/></a:p>'
        )
    return f'<p:sp><p:nvSpPr><p:cNvPr id="{identity}" name="Text {identity}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr><p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{width}" cy="{height}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/><a:ln><a:noFill/></a:ln></p:spPr><p:txBody><a:bodyPr wrap="square"><a:normAutofit/></a:bodyPr><a:lstStyle/>{"".join(paragraphs)}</p:txBody></p:sp>'


def build_deck(slides):
    if not isinstance(slides, list) or not 1 <= len(slides) <= 200:
        raise ValueError("Add between 1 and 200 slides before exporting.")
    for index, slide in enumerate(slides, 1):
        if (
            not isinstance(slide, dict)
            or not str(slide.get("title") or "").strip()
            or not str(slide.get("body") or "").strip()
        ):
            raise ValueError(f"Slide {index}: add a title and content before exporting.")
        if len(slide["title"]) > 500 or len(slide["body"]) > 12000:
            raise ValueError(f"Slide {index}: split this content across more slides.")
    content_types = '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
    parts = {
        "/ppt/presentation.xml": "presentationml.presentation.main",
        "/ppt/slideMasters/slideMaster1.xml": "presentationml.slideMaster",
        "/ppt/slideLayouts/slideLayout1.xml": "presentationml.slideLayout",
        "/ppt/theme/theme1.xml": "theme",
    }
    parts.update({f"/ppt/slides/slide{i}.xml": "presentationml.slide" for i in range(1, len(slides) + 1)})
    content_types += "".join(
        f'<Override PartName="{name}" ContentType="application/vnd.openxmlformats-officedocument.{kind}+xml"/>'
        for name, kind in parts.items()
    )
    package = {
        "[Content_Types].xml": XML
        + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        + content_types
        + "</Types>",
        "_rels/.rels": relationships([("rId1", "officeDocument", "ppt/presentation.xml")]),
    }
    package["ppt/presentation.xml"] = (
        XML
        + f'<p:presentation xmlns:p="{P}" xmlns:a="{A}" xmlns:r="{R}"><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst><p:sldIdLst>'
        + "".join(f'<p:sldId id="{255 + i}" r:id="rId{i + 1}"/>' for i in range(1, len(slides) + 1))
        + '</p:sldIdLst><p:sldSz cx="12192000" cy="6858000" type="screen16x9"/><p:notesSz cx="6858000" cy="9144000"/></p:presentation>'
    )
    package["ppt/_rels/presentation.xml.rels"] = relationships(
        [
            ("rId1", "slideMaster", "slideMasters/slideMaster1.xml"),
            *[(f"rId{i + 1}", "slide", f"slides/slide{i}.xml") for i in range(1, len(slides) + 1)],
        ]
    )
    package["ppt/slideMasters/slideMaster1.xml"] = (
        XML
        + f'<p:sldMaster xmlns:p="{P}" xmlns:a="{A}" xmlns:r="{R}"><p:cSld name="Evidrise"><p:spTree>{GROUP}</p:spTree></p:cSld><p:clrMap {COLOURS}/><p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst><p:txStyles><p:titleStyle/><p:bodyStyle/><p:otherStyle/></p:txStyles></p:sldMaster>'
    )
    package["ppt/slideMasters/_rels/slideMaster1.xml.rels"] = relationships(
        [
            ("rId1", "slideLayout", "../slideLayouts/slideLayout1.xml"),
            ("rId2", "theme", "../theme/theme1.xml"),
        ]
    )
    package["ppt/slideLayouts/slideLayout1.xml"] = (
        XML
        + f'<p:sldLayout xmlns:p="{P}" xmlns:a="{A}" xmlns:r="{R}" type="blank" preserve="1"><p:cSld name="Blank"><p:spTree>{GROUP}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>'
    )
    package["ppt/slideLayouts/_rels/slideLayout1.xml.rels"] = relationships(
        [("rId1", "slideMaster", "../slideMasters/slideMaster1.xml")]
    )
    colours = {
        "dk1": "142333",
        "lt1": "FFFFFF",
        "dk2": "374151",
        "lt2": "FFF7ED",
        "accent1": "F97316",
        "accent2": "1E3A5F",
        "accent3": "0F766E",
        "accent4": "7C3AED",
        "accent5": "D97706",
        "accent6": "64748B",
        "hlink": "2563EB",
        "folHlink": "7C3AED",
    }
    scheme = "".join(f'<a:{key}><a:srgbClr val="{colour}"/></a:{key}>' for key, colour in colours.items())
    fill = '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
    line = '<a:ln w="12700">' + fill + '<a:prstDash val="solid"/></a:ln>'
    package["ppt/theme/theme1.xml"] = (
        XML
        + f'<a:theme xmlns:a="{A}" name="Evidrise"><a:themeElements><a:clrScheme name="Evidrise">{scheme}</a:clrScheme><a:fontScheme name="Evidrise"><a:majorFont><a:latin typeface="Aptos Display"/><a:ea typeface=""/><a:cs typeface=""/></a:majorFont><a:minorFont><a:latin typeface="Aptos"/><a:ea typeface=""/><a:cs typeface=""/></a:minorFont></a:fontScheme><a:fmtScheme name="Evidrise"><a:fillStyleLst>{fill * 3}</a:fillStyleLst><a:lnStyleLst>{line * 3}</a:lnStyleLst><a:effectStyleLst>{"<a:effectStyle><a:effectLst/></a:effectStyle>" * 3}</a:effectStyleLst><a:bgFillStyleLst>{fill * 3}</a:bgFillStyleLst></a:fmtScheme></a:themeElements><a:objectDefaults/><a:extraClrSchemeLst/></a:theme>'
    )
    for index, slide in enumerate(slides, 1):
        accent = '<p:sp><p:nvSpPr><p:cNvPr id="2" name="Accent"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="180000" cy="6858000"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:solidFill><a:srgbClr val="F97316"/></a:solidFill><a:ln><a:noFill/></a:ln></p:spPr></p:sp>'
        shapes = (
            accent
            + text_shape(3, slide["title"], title=True)
            + text_shape(4, slide["body"])
            + text_shape(5, f"Evidrise · Monthly assignment · {index} / {len(slides)}", footer=True)
        )
        package[f"ppt/slides/slide{index}.xml"] = (
            XML
            + f'<p:sld xmlns:p="{P}" xmlns:a="{A}" xmlns:r="{R}"><p:cSld><p:bg><p:bgPr><a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill><a:effectLst/></p:bgPr></p:bg><p:spTree>{GROUP}{shapes}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>'
        )
        package[f"ppt/slides/_rels/slide{index}.xml.rels"] = relationships(
            [("rId1", "slideLayout", "../slideLayouts/slideLayout1.xml")]
        )
    output = io.BytesIO()
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        for name, body in package.items():
            archive.writestr(name, body.encode("utf-8"))
    return output.getvalue()
