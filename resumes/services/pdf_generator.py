
from django.template.loader import render_to_string
from django.http import HttpResponse
from django.utils.text import slugify
from weasyprint import HTML
from django.conf import settings


def generate_pdf(template_name, context, filename, *, as_attachment=True):
    html_string = render_to_string(
        template_name,
        context
    )

    pdf_file = HTML(
        string=html_string,
        base_url=settings.BASE_DIR.as_uri()
    ).write_pdf()

    response = HttpResponse(
        pdf_file,
        content_type="application/pdf"
    )

    safe_filename = slugify(filename)

    disposition = "attachment" if as_attachment else "inline"
    response["Content-Disposition"] = f'{disposition}; filename="{safe_filename}.pdf"'

    return response
