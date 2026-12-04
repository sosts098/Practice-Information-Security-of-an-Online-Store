"""Выгрузки заказа в xlsx и справки в docx."""

from io import BytesIO

from django.http import HttpResponse
from docx import Document
from openpyxl import Workbook


def buyer_title(order):
    """Имя в выгрузке: полное имя учётки или имя гостя с формы."""
    if order.user_id:
        return order.user.get_full_name() or order.user.username
    return order.buyer_name


def order_xlsx(order):
    book = Workbook()
    sheet = book.active
    sheet.title = "Заказ"
    sheet.append(["Номер", order.number])
    sheet.append(["Покупатель", buyer_title(order)])
    sheet.append(["Телефон", order.phone])
    sheet.append(["Адрес", order.address])
    sheet.append(["Статус", order.get_status_display()])
    sheet.append([])
    sheet.append(["Товар", "Цена", "Кол-во", "Сумма"])
    for line in order.lines.all():
        sheet.append([line.title, float(line.price), line.qty, float(line.line_sum())])
    sheet.append([])
    sheet.append(["Итого", "", "", float(order.total)])
    raw = BytesIO()
    book.save(raw)
    response = HttpResponse(
        raw.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{order.number}.xlsx"'
    return response


def order_docx(order):
    """Собирает справку по заказу в Word."""
    doc = Document()
    doc.add_heading(f"Справка по заказу {order.number}", level=1)
    doc.add_paragraph("Интернет-магазин «Авто-Развитие», ОГРНИП 321774600220732.")
    doc.add_paragraph(f"Покупатель: {buyer_title(order)}")
    doc.add_paragraph(f"Телефон: {order.phone}")
    doc.add_paragraph(f"Адрес: {order.address}")
    doc.add_paragraph(f"Статус: {order.get_status_display()}")
    table = doc.add_table(rows=1, cols=4)
    head = table.rows[0].cells
    head[0].text = "Товар"
    head[1].text = "Цена"
    head[2].text = "Кол-во"
    head[3].text = "Сумма"
    for line in order.lines.all():
        row = table.add_row().cells
        row[0].text = line.title
        row[1].text = str(line.price)
        row[2].text = str(line.qty)
        row[3].text = str(line.line_sum())
    doc.add_paragraph(f"Итого: {order.total} руб.")
    doc.add_paragraph("Документ сформирован из личного кабинета сайта.")
    raw = BytesIO()
    doc.save(raw)
    response = HttpResponse(
        raw.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    response["Content-Disposition"] = f'attachment; filename="{order.number}.docx"'
    return response


def incident_docx(incident):
    doc = Document()
    doc.add_heading("Карточка инцидента ИБ", level=1)
    doc.add_paragraph(incident.title)
    doc.add_paragraph(f"Уровень: {incident.get_level_display()}")
    doc.add_paragraph(f"Состояние: {incident.get_state_display()}")
    doc.add_paragraph(incident.description)
    if incident.closed_note:
        doc.add_paragraph(f"Закрытие: {incident.closed_note}")
    doc.add_paragraph("Автор отчёта: Лукьянов Александр Дмитриевич")
    raw = BytesIO()
    doc.save(raw)
    response = HttpResponse(
        raw.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    response["Content-Disposition"] = f'attachment; filename="incident-{incident.id}.docx"'
    return response
