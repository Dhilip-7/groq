"""
doc_generator.py — Shared across all 4 LegalMitra variants
════════════════════════════════════════════════════════════
Generates formatted .docx legal documents:
  RTI Application | FIR Draft | Legal Notice | Complaint Letter
"""
import os
from datetime import datetime
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from dotenv import load_dotenv

load_dotenv()
_BACKEND_DIR  = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(_BACKEND_DIR)
OUTPUT_DIR    = os.getenv("DOC_OUTPUT_DIR", os.path.join(_PROJECT_ROOT, "data", "generated_docs"))


class DocumentGenerator:
    def __init__(self):
        os.makedirs(OUTPUT_DIR, exist_ok=True)

    def generate(self, doc_type, user_name, user_address,
                 issue_description, authority_name="", respondent_name="") -> str:
        fn = {
            "rti":          self._rti,
            "fir":          self._fir,
            "legal_notice": self._legal_notice,
            "complaint":    self._complaint
        }
        return fn.get(doc_type, self._complaint)(
            user_name, user_address, issue_description, authority_name, respondent_name
        )

    def _base(self, title: str):
        doc = Document()
        doc.styles["Normal"].font.name = "Times New Roman"
        doc.styles["Normal"].font.size = Pt(12)
        for s in doc.sections:
            s.top_margin = s.bottom_margin = Inches(1)
            s.left_margin = s.right_margin = Inches(1.25)
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(title)
        r.bold = True
        r.font.size = Pt(14)
        r.font.color.rgb = RGBColor(0x0D, 0x1B, 0x2A)
        doc.add_paragraph().add_run("━" * 50).font.size = Pt(9)
        doc.add_paragraph()
        return doc

    def _save(self, doc, prefix: str) -> str:
        ts   = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = os.path.join(OUTPUT_DIR, f"{prefix}_{ts}.docx")
        doc.save(path)
        return path

    def _bold(self, doc, text):
        doc.add_paragraph().add_run(text).bold = True

    def _bullets(self, doc, items):
        for item in items:
            doc.add_paragraph(f"   •  {item}")

    def _rti(self, name, addr, issue, authority="", respondent=""):
        doc  = self._base("APPLICATION UNDER RIGHT TO INFORMATION ACT, 2005")
        date = datetime.now().strftime("%d %B %Y")
        p = doc.add_paragraph(f"Date: {date}"); p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        doc.add_paragraph()
        doc.add_paragraph().add_run(
            f"To,\nThe Public Information Officer,\n{authority or '[Authority Name]'},\n[Address]")
        doc.add_paragraph()
        self._bold(doc, "Subject: Application under RTI Act 2005 — Section 6(1)")
        doc.add_paragraph(); doc.add_paragraph("Respected Sir/Madam,"); doc.add_paragraph()
        doc.add_paragraph(
            f"I, {name}, residing at {addr}, request the following information "
            "under Section 6(1) of the RTI Act 2005:")
        doc.add_paragraph()
        self._bold(doc, "INFORMATION SOUGHT:")
        for i, item in enumerate([
            f"Complete details regarding: {issue}",
            "Current status and action taken to date",
            "Names and designations of officials responsible",
            "Expected timeline for resolution",
            "Copies of all relevant orders, notices, or communications"
        ], 1):
            doc.add_paragraph(f"  {i}. {item}")
        doc.add_paragraph()
        doc.add_paragraph(
            "I am willing to pay the prescribed fee. Please provide information within 30 days "
            "as required under Section 7(1) of the RTI Act 2005.")
        doc.add_paragraph(); doc.add_paragraph(); doc.add_paragraph("Yours faithfully,")
        doc.add_paragraph(); doc.add_paragraph()
        doc.add_paragraph(f"Name:    {name}")
        doc.add_paragraph(f"Address: {addr}")
        doc.add_paragraph(f"Date:    {date}")
        p = doc.add_paragraph()
        p.add_run("Note: ").bold = True
        p.add_run(
            "If no response within 30 days, file First Appeal under Section 19. "
            "Second appeal lies with the State/Central Information Commission."
        ).font.size = Pt(10)
        return self._save(doc, "RTI_Application")

    def _fir(self, name, addr, issue, authority="", respondent=""):
        doc  = self._base("COMPLAINT FOR REGISTRATION OF FIR")
        date = datetime.now().strftime("%d %B %Y")
        p = doc.add_paragraph(f"Date: {date}"); p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        doc.add_paragraph()
        doc.add_paragraph().add_run("To,\nThe Station House Officer,\n[Police Station Name],\n[District, State]")
        doc.add_paragraph()
        self._bold(doc, "Subject: Complaint requesting registration of FIR")
        doc.add_paragraph(); doc.add_paragraph("Respected Sir/Madam,"); doc.add_paragraph()
        doc.add_paragraph(
            f"I, {name}, residing at {addr}, submit this complaint and request FIR registration.")
        doc.add_paragraph()
        self._bold(doc, "FACTS OF THE COMPLAINT:")
        doc.add_paragraph(issue); doc.add_paragraph()
        self._bold(doc, "ACCUSED / RESPONDENT:")
        doc.add_paragraph(respondent or "[Name of accused / Unknown]")
        doc.add_paragraph(); self._bold(doc, "RELIEF SOUGHT:")
        self._bullets(doc, [
            "Register FIR under applicable sections of IPC / IT Act",
            "Immediate investigation into the matter",
            "Recovery of loss or damages caused",
            "Arrest of accused and due legal action"
        ])
        doc.add_paragraph()
        doc.add_paragraph("I affirm all facts stated are true. I am prepared to assist the investigation.")
        doc.add_paragraph(); doc.add_paragraph(); doc.add_paragraph("Yours faithfully,")
        doc.add_paragraph(); doc.add_paragraph()
        doc.add_paragraph(f"Name:    {name}")
        doc.add_paragraph(f"Address: {addr}")
        doc.add_paragraph(f"Date:    {date}")
        doc.add_paragraph( "Contact: [Phone Number]")
        p = doc.add_paragraph()
        p.add_run("Note: ").bold = True
        p.add_run(
            "If police refuse FIR, send by Registered Post to SP/Commissioner. "
            "Or approach Magistrate under CrPC Section 156(3)."
        ).font.size = Pt(10)
        return self._save(doc, "FIR_Draft")

    def _legal_notice(self, name, addr, issue, authority="", respondent=""):
        doc  = self._base("LEGAL NOTICE")
        date = datetime.now().strftime("%d %B %Y")
        p = doc.add_paragraph(f"Date: {date}"); p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        doc.add_paragraph()
        doc.add_paragraph().add_run(
            f"To,\n{respondent or '[Respondent Name]'},\n[Address of Respondent]")
        doc.add_paragraph()
        self._bold(doc, "Subject: Legal Notice — Demanding cessation of illegal action")
        doc.add_paragraph(); doc.add_paragraph("WITHOUT PREJUDICE"); doc.add_paragraph()
        doc.add_paragraph(
            f"Under instructions from my client {name}, residing at {addr}, "
            "I hereby issue this Legal Notice:")
        doc.add_paragraph(); self._bold(doc, "STATEMENT OF FACTS:"); doc.add_paragraph(issue)
        doc.add_paragraph(); self._bold(doc, "DEMANDS:")
        self._bullets(doc, [
            "Immediately cease and desist from the illegal action",
            "Restore original situation / provide full compensation for damages",
            "Respond in writing within 15 days of receipt",
            "Failure will result in legal proceedings without further notice"
        ])
        doc.add_paragraph()
        doc.add_paragraph(
            "If you fail to comply within 15 days, my client will initiate proceedings at your risk and cost.")
        doc.add_paragraph(); doc.add_paragraph(); doc.add_paragraph(f"Issued by: {name}")
        doc.add_paragraph(f"Address: {addr}"); doc.add_paragraph(f"Date: {date}")
        return self._save(doc, "Legal_Notice")

    def _complaint(self, name, addr, issue, authority="", respondent=""):
        doc  = self._base("FORMAL COMPLAINT LETTER")
        date = datetime.now().strftime("%d %B %Y")
        p = doc.add_paragraph(f"Date: {date}"); p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        doc.add_paragraph()
        doc.add_paragraph().add_run(f"To,\nThe {authority or 'Concerned Authority'},\n[Address]")
        doc.add_paragraph()
        self._bold(doc, "Subject: Formal Complaint — Request for Immediate Action")
        doc.add_paragraph(); doc.add_paragraph("Respected Sir/Madam,"); doc.add_paragraph()
        doc.add_paragraph(
            f"I, {name}, residing at {addr}, submit this formal complaint and request immediate action:")
        doc.add_paragraph(); self._bold(doc, "COMPLAINT DETAILS:"); doc.add_paragraph(issue)
        doc.add_paragraph(); self._bold(doc, "RELIEF REQUESTED:")
        self._bullets(doc, [
            "Immediate investigation of this complaint",
            "Strict action against responsible parties",
            "Written acknowledgement within 7 days",
            "Regular updates on action taken"
        ])
        doc.add_paragraph()
        doc.add_paragraph(
            "If no action within 30 days, I reserve the right to approach higher authorities and courts.")
        doc.add_paragraph(); doc.add_paragraph(); doc.add_paragraph("Yours faithfully,")
        doc.add_paragraph(); doc.add_paragraph()
        doc.add_paragraph(f"Name:       {name}")
        doc.add_paragraph(f"Address:    {addr}")
        doc.add_paragraph(f"Date:       {date}")
        doc.add_paragraph( "Enclosures: [List supporting documents]")
        return self._save(doc, "Complaint_Letter")
