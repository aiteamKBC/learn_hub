"""Certificate PDF (A4 landscape) with a QR code to the public verification page.

Generated on request (about 20 ms) instead of stored: the data is immutable and a
template change then applies everywhere. The TEMPLATE drives the drawing: its layout
(style, colours, wording, what to show), signatory and signature image, and whether the
QR code is printed (catalog.certificates.LAYOUT_DEFAULTS lists the layout keys). Text is
drawn as plain strings, so a course title or name can never inject markup.
"""

import io
import logging

from django.conf import settings
from django.core.cache import cache
from reportlab.graphics import renderPDF
from reportlab.graphics.barcode import qr
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

log = logging.getLogger(__name__)
# Warm "paper" palette, kept in step with features/console/certificate-preview.tsx so the
# downloaded PDF matches the on-screen preview. The template's accent colour tints the
# highlights (frame line, medal, seal); the base warm look is the same for every template.
PAPER = colors.HexColor("#FDF7EE")
FRAME = colors.HexColor("#E7C08D")
HEADING = colors.HexColor("#8A5A34")
MUTED = colors.HexColor("#6B5B52")
INK = colors.HexColor("#2A2320")


def _fit(c: canvas.Canvas, text: str, font: str, size: float, max_width: float) -> float:
    while size > 10 and c.stringWidth(text, font, size) > max_width:
        size -= 1
    return size


def _storage_image(url: str, *, cache_prefix: str, max_bytes: int) -> ImageReader | None:
    """The signature image from our own storage (never any other host), cached an hour.
    A storage problem prints the signatory's name instead of failing the certificate."""
    from core import storage

    if not url or not storage.configured():
        return None
    prefix = f"{storage.account_url()}/{settings.AZURE_STORAGE['CONTAINER']}/"
    if not url.startswith(prefix):
        return None
    key = f"{cache_prefix}:{url}"
    data = cache.get(key)
    if data is None:
        from urllib.parse import unquote

        try:
            import httpx

            r = httpx.get(storage.download_url(unquote(url[len(prefix) :])), timeout=3)
            r.raise_for_status()
            data = r.content if len(r.content) <= max_bytes else b""
        except Exception:  # noqa: BLE001 - a missing image must never break the certificate
            log.warning("certificate image could not be loaded")
            data = b""
        cache.set(key, data, 3600)
    return ImageReader(io.BytesIO(data)) if data else None


def _signature_image(url: str) -> ImageReader | None:
    return _storage_image(url, cache_prefix="cert-sig", max_bytes=1_000_000)


def _artwork_image(url: str) -> ImageReader | None:
    return _storage_image(url, cache_prefix="cert-artwork", max_bytes=8_000_000)


def _frame(c: canvas.Canvas, width: float, height: float, accent) -> None:
    """Warm double frame with soft tan rings bleeding off two corners."""
    c.saveState()
    c.setStrokeColor(FRAME)
    c.setStrokeAlpha(0.25)
    c.setLineWidth(9 * mm)
    c.circle(10 * mm, height - 8 * mm, 34 * mm, stroke=1, fill=0)
    c.circle(width - 12 * mm, 8 * mm, 40 * mm, stroke=1, fill=0)
    c.restoreState()
    c.setStrokeColor(FRAME)
    c.setLineWidth(3)
    c.roundRect(10 * mm, 10 * mm, width - 20 * mm, height - 20 * mm, 8 * mm, stroke=1, fill=0)
    c.setStrokeColor(accent)
    c.setLineWidth(0.8)
    c.roundRect(14 * mm, 14 * mm, width - 28 * mm, height - 28 * mm, 6 * mm, stroke=1, fill=0)


def _medal(c: canvas.Canvas, x: float, y: float, accent) -> None:
    """The small award medallion under the platform name: a ring with a ribbon."""
    c.setFillColor(accent)
    for dx in (-2.3 * mm, 2.3 * mm):  # two ribbon tails first, behind the ring
        p = c.beginPath()
        p.moveTo(x + dx - 1.7 * mm, y - 3.5 * mm)
        p.lineTo(x + dx + 1.7 * mm, y - 3.5 * mm)
        p.lineTo(x + dx, y - 8.5 * mm)
        p.close()
        c.drawPath(p, fill=1, stroke=0)
    c.setStrokeColor(accent)
    c.setLineWidth(1.6)
    c.circle(x, y, 5 * mm, stroke=1, fill=0)
    c.setFillColor(accent)
    c.circle(x, y, 1.7 * mm, stroke=0, fill=1)


def _seal(c: canvas.Canvas, x: float, y: float, accent) -> None:
    """Verified-credential seal: an accent ring with a soft tint and a tick."""
    c.saveState()
    c.setFillColor(accent)
    c.setFillAlpha(0.10)
    c.circle(x, y, 9 * mm, stroke=0, fill=1)
    c.restoreState()
    c.setStrokeColor(accent)
    c.setLineWidth(1.2)
    c.circle(x, y, 9 * mm, stroke=1, fill=0)
    c.setLineWidth(1.8)
    c.setLineCap(1)
    c.line(x - 3 * mm, y + 0.2 * mm, x - 0.8 * mm, y - 2.3 * mm)
    c.line(x - 0.8 * mm, y - 2.3 * mm, x + 3.4 * mm, y + 3 * mm)
    c.setLineCap(0)


def render(cert, template=None, *, preview=False) -> bytes:
    """`cert` needs verification_code, recipient_name, course_title, issued_at, cpd_hours,
    instructor_names (a real Certificate, or sample values for the console preview)."""
    from apps.catalog.certificates import clean_layout
    from apps.platform.services import get_setting

    layout = clean_layout(getattr(template, "layout", None) or {})
    accent = colors.HexColor(layout["accent"])
    platform = str(get_setting("general.platform_name") or "LearnHub")

    buf = io.BytesIO()
    width, height = landscape(A4)
    c = canvas.Canvas(buf, pagesize=(width, height))
    c.setTitle("Certificate preview - not issued" if preview else f"Certificate {cert.verification_code}")
    c.setAuthor(platform)
    c.setFillColor(PAPER)
    c.rect(0, 0, width, height, stroke=0, fill=1)
    artwork = _artwork_image(layout.get("artwork_image_url", ""))
    if artwork is not None:
        c.drawImage(artwork, 0, 0, width=width, height=height, preserveAspectRatio=False, mask="auto")
    else:
        _frame(c, width, height, accent)

    cx = width / 2
    if layout["show_platform"]:
        c.setFillColor(accent)
        c.setFont("Helvetica-Bold", 13)
        c.drawCentredString(cx, height - 30 * mm, platform.upper()[:60])
    if artwork is None:
        _medal(c, cx, height - 44 * mm, accent)

    c.setFillColor(HEADING)
    c.setFont("Helvetica-Bold", _fit(c, layout["heading"].upper(), "Helvetica-Bold", 15, width - 110 * mm))
    c.drawCentredString(cx, height - 60 * mm, layout["heading"].upper())
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 12)
    c.drawCentredString(cx, height - 71 * mm, layout["intro"])

    name = cert.recipient_name or "Learner"
    c.setFillColor(INK)
    c.setFont("Times-Bold", _fit(c, name, "Times-Bold", 30, width - 90 * mm))
    c.drawCentredString(cx, height - 87 * mm, name)

    c.setFillColor(MUTED)
    c.setFont("Helvetica", 12)
    c.drawCentredString(cx, height - 99 * mm, layout["completion"])
    title = cert.course_title
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", _fit(c, title, "Helvetica-Bold", 20, width - 90 * mm))
    c.drawCentredString(cx, height - 111 * mm, title)

    details = ["Preview only - not issued"] if preview else [f"Issued {cert.issued_at:%d %B %Y} (UTC)"]
    if layout["show_cpd"] and cert.cpd_hours:
        details.append(f"{cert.cpd_hours} CPD hours")
    if layout["show_instructor"] and cert.instructor_names:
        details.append(f"Instructor: {cert.instructor_names[:120]}")
    if getattr(cert, "expires_at", None):
        details.append(f"Valid until {cert.expires_at:%d %B %Y}")
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 10)
    c.drawCentredString(cx, height - 122 * mm, "   ·   ".join(details))

    if template is not None and template.signatory_name:
        image = _signature_image(template.signature_image_url)
        if image is not None:
            c.drawImage(
                image, 28 * mm, 42 * mm, width=56 * mm, height=16 * mm, preserveAspectRatio=True, mask="auto"
            )
        else:  # the name in a script-like face stands in for the signature
            c.setFillColor(accent)
            c.setFont("Times-Italic", 18)
            c.drawString(30 * mm, 44 * mm, template.signatory_name[:40])
        c.setStrokeColor(colors.HexColor("#B8A38E"))
        c.setLineWidth(0.8)
        c.line(28 * mm, 40 * mm, 92 * mm, 40 * mm)
        c.setFillColor(INK)
        c.setFont("Helvetica-Bold", 11)
        c.drawString(28 * mm, 34 * mm, template.signatory_name[:60])
        c.setFillColor(MUTED)
        c.setFont("Helvetica", 10)
        c.drawString(28 * mm, 29 * mm, template.signatory_title[:60])

    if layout["show_seal"]:
        _seal(c, cx, 34 * mm, accent)

    if not preview and (template is None or template.show_qr_code):
        url = f"{settings.FRONTEND_URL}/verify/{cert.verification_code}"
        widget = qr.QrCodeWidget(url)
        x0, y0, x1, y1 = widget.getBounds()
        box = 26 * mm
        d = Drawing(box, box, transform=[box / (x1 - x0), 0, 0, box / (y1 - y0), 0, 0])
        d.add(widget)
        renderPDF.draw(d, c, width - 54 * mm, 26 * mm)
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 8)
    c.drawRightString(width - 22 * mm, 20 * mm, f"Verify: {cert.verification_code}")

    c.showPage()
    c.save()
    return buf.getvalue()
