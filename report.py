import io

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from fpdf import FPDF
from matplotlib.ticker import MaxNLocator

import settings
from pipeline import time_label

ACCENT = (31, 95, 209)
GREY = (90, 90, 90)
ROAD_NAMES = {"one_way": "Divided road or one-way street", "two_way": "Two-way road (no divider)"}
WRONG_TITLES = {"wrong-way": "Wrong-way driving", "wrong-side": "Wrong-side driving"}
DISTANCE_SOURCES = {"map": "measured on a satellite map", "typed": "entered by the user",
                    "tape": "measured with a tape", "unknown": "source unknown"}


def safe(text):
    return str(text).encode("latin-1", "replace").decode("latin-1")


def duration_label(seconds):
    minutes, secs = divmod(int(round(seconds)), 60)
    return f"{minutes} min {secs:02d} s"


def volume_figure(results):
    volume = results["volume"]
    recorded_at = results["scene"].get("recorded_at")
    starts = [i * volume["bin_s"] for i in range(len(volume["per_bin"]))]
    labels = [time_label(s, recorded_at) for s in starts]
    figure, axis = plt.subplots(figsize=(7.5, 2.6))
    axis.bar(range(len(labels)), volume["per_bin"], color="#2a78d6", width=0.8)
    axis.set_xticks(range(len(labels)))
    step = max(1, len(labels) // 12)
    axis.set_xticklabels([lab if i % step == 0 else "" for i, lab in enumerate(labels)], fontsize=8)
    axis.set_ylabel(f"Vehicles per {volume['bin_s']} s", fontsize=8)
    axis.set_xlabel("Clock time" if recorded_at else "Time into the video (min:s)", fontsize=8)
    axis.spines[["top", "right"]].set_visible(False)
    axis.tick_params(axis="y", labelsize=8)
    axis.yaxis.set_major_locator(MaxNLocator(integer=True))
    figure.tight_layout()
    return figure


def speed_figure(results):
    values = [s["kmh"] for s in results["speeds"]]
    limit = results["scene"].get("speed_limit_kmh")
    figure, axis = plt.subplots(figsize=(7.5, 2.6))
    top = max(values + [settings.WHO_LIMIT_KMH + 10, (limit or 0) + 10])
    bins = list(range(0, int(top) + 10, 5))
    axis.hist(values, bins=bins, color="#2a78d6", edgecolor="white")
    axis.axvline(settings.WHO_LIMIT_KMH, color="#c98500", linestyle="--", linewidth=1.5,
                 label=f"WHO recommendation ({settings.WHO_LIMIT_KMH} km/h)")
    if limit:
        axis.axvline(limit, color="#c62828", linestyle="-", linewidth=1.5, label=f"Legal limit ({limit:g} km/h)")
    axis.set_xlabel("Speed (km/h)", fontsize=8)
    axis.set_ylabel("Vehicles", fontsize=8)
    axis.legend(fontsize=7, frameon=False)
    axis.spines[["top", "right"]].set_visible(False)
    axis.tick_params(labelsize=8)
    axis.yaxis.set_major_locator(MaxNLocator(integer=True))
    figure.tight_layout()
    return figure


class ReportPDF(FPDF):
    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(*GREY)
        self.cell(0, 8, f"ChowkCheck road safety report - page {self.page_no()}", align="C")


def start(title):
    pdf = ReportPDF(format="A4")
    pdf.set_auto_page_break(True, margin=16)
    pdf.set_margins(15, 15, 15)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 20)
    pdf.set_text_color(*ACCENT)
    pdf.cell(0, 11, safe(title), new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)
    pdf.set_font("Helvetica", "", 10)
    return pdf


def heading(pdf, text):
    if pdf.get_y() > pdf.page_break_trigger - 30:
        pdf.add_page()
    pdf.ln(3)
    pdf.set_font("Helvetica", "B", 13)
    pdf.set_text_color(*ACCENT)
    pdf.cell(0, 8, safe(text), new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)
    pdf.set_font("Helvetica", "", 10)


def paragraph(pdf, text, size=10):
    pdf.set_font("Helvetica", "", size)
    pdf.multi_cell(0, 5.2, safe(text), new_x="LMARGIN", new_y="NEXT")


def bullets(pdf, items):
    pdf.set_font("Helvetica", "", 10)
    for item in items:
        pdf.multi_cell(0, 5.2, safe(f"-  {item}"), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(0.8)


def table(pdf, rows, widths):
    pdf.set_font("Helvetica", "", 9.5)
    with pdf.table(col_widths=widths, text_align="LEFT", line_height=6, first_row_as_headings=True) as grid:
        for row in rows:
            cells = grid.row()
            for item in row:
                cells.cell(safe(item))
    pdf.ln(2)


def picture(pdf, image, max_height=95):
    ok, encoded = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 85])
    if not ok:
        return
    h, w = image.shape[:2]
    width = pdf.epw
    height = width * h / w
    if height > max_height:
        height = max_height
        width = height * w / h
    if pdf.get_y() + height > pdf.page_break_trigger:
        pdf.add_page()
    pdf.image(io.BytesIO(encoded.tobytes()), x=pdf.l_margin + (pdf.epw - width) / 2, w=width, h=height)
    pdf.ln(2)


def chart(pdf, figure):
    buffer = io.BytesIO()
    figure.savefig(buffer, format="png", dpi=170)
    plt.close(figure)
    buffer.seek(0)
    height = pdf.epw * 2.6 / 7.5
    if pdf.get_y() + height > pdf.page_break_trigger:
        pdf.add_page()
    pdf.image(buffer, x=pdf.l_margin, w=pdf.epw, h=height)
    pdf.ln(2)


def info_lines(pdf, pairs):
    for name, value in pairs:
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(52, 5.6, safe(name))
        pdf.set_font("Helvetica", "", 10)
        pdf.multi_cell(0, 5.6, safe(value), new_x="LMARGIN", new_y="NEXT")


def percent(part, whole):
    return f"{part / whole * 100:.1f}%" if whole else "-"


def video_report(results, image):
    scene = results["scene"]
    volume = results["volume"]
    wrong = results["wrong"]
    speed = results["speed_summary"]
    score = results["rating"]
    pdf = start("ChowkCheck - Road Safety Report")
    distance = "Not given (speeds not measured)"
    if scene["distance_m"]:
        distance = f"{scene['distance_m']:g} m ({DISTANCE_SOURCES[scene['distance_method']]})"
    info_lines(pdf, [
        ("Video", results["source"]),
        ("Analysed on", results["created"]),
        ("Video length", duration_label(results["duration_s"])),
        ("Recorded at", scene["recorded_at"] or "Not given"),
        ("Road type", ROAD_NAMES[scene["road_type"]]),
        ("Distance between lines", distance),
        ("Legal speed limit", f"{scene['speed_limit_kmh']:g} km/h" if scene["speed_limit_kmh"] else "Not given"),
    ])
    if image is not None:
        heading(pdf, "The road")
        picture(pdf, image)
        notes = "People and vehicles are pixelated. Every vehicle is counted when it crosses line A."
        if scene["road_type"] == "two_way" and results["a_to_b_side"] is not None:
            notes += " Blue half: traffic moving from line A to line B. Orange half: traffic moving from B to A."
            if results["a_to_b_side_inferred"]:
                notes += " These directions were worked out from the traffic itself, so please check them."
        paragraph(pdf, notes, 9)

    heading(pdf, f"Safety rating: {score['rating']} / 10")
    table(pdf, [
        ["Factor", "What was measured", "Points lost"],
        ["Speed", score["speed_note"], f"{score['speed_points']} of {score['speed_max']}"],
        [WRONG_TITLES[wrong["kind"]], score["wrong_note"], f"{score['wrong_points']} of {score['wrong_max']}"],
        ["Rating", "10 minus the points lost, never below 1", f"{score['rating']} / 10"],
    ], (34, 112, 34))
    paragraph(pdf, "This rating is an indicator for discussion, not an official road safety audit. It does not "
                   "measure lighting, potholes, footpaths, how long pedestrians wait to cross, or accident history.", 9)

    heading(pdf, "Traffic volume")
    rows = [["Vehicle type", "Count", "Share"]]
    rows += [[kind, str(n), percent(n, volume["total"])] for kind, n in results["counts"].items()]
    rows.append(["Total", str(volume["total"]), "100%" if volume["total"] else "-"])
    table(pdf, rows, (70, 50, 60))
    lines = []
    if volume["per_hour"] is not None:
        lines.append(f"About {volume['per_hour']:,} vehicles per hour "
                     f"(estimated from {duration_label(results['duration_s'])} of video).")
    if results["peak"]:
        lines.append(f"Busiest period: {results['peak']} ({volume['peak_count']} vehicles).")
    paragraph(pdf, " ".join(lines))
    if volume["total"]:
        chart(pdf, volume_figure(results))

    heading(pdf, WRONG_TITLES[wrong["kind"]])
    if wrong["kind"] == "wrong-side" and results["a_to_b_side"] is None:
        paragraph(pdf, "The direction of each half of the road could not be worked out, so wrong-side driving "
                       "was not measured. Set it by hand and analyse again.")
    else:
        paragraph(pdf, f"{wrong['total']} of {volume['total']} vehicles ({percent(wrong['total'], volume['total'])}) "
                       f"drove the wrong way. Vehicles whose direction could be checked: {wrong['checked']}.")
        if wrong["by_type"]:
            table(pdf, [["Vehicle type", "Count"]] + [[k, str(n)] for k, n in wrong["by_type"].items()], (90, 90))
        if wrong["undetermined"]:
            paragraph(pdf, f"{wrong['undetermined']} vehicles stayed too close to the centre line to be judged.", 9)

    heading(pdf, "Speed")
    if speed["count"]:
        rows = [["Measure", "Value"],
                ["Vehicles measured", str(speed["count"])],
                ["Average speed", f"{speed['average']:.1f} km/h"],
                ["Median speed", f"{speed['median']:.1f} km/h"],
                ["Fastest", f"{speed['max']:.1f} km/h"],
                [f"Faster than {settings.WHO_LIMIT_KMH} km/h (WHO)", f"{speed['over_who']} ({speed['over_who_share']:.0%})"]]
        if speed["over_limit"] is not None:
            rows.append([f"Speeding (over {scene['speed_limit_kmh']:g} km/h legal limit)",
                         f"{speed['over_limit']} ({speed['over_limit_share']:.0%})"])
        table(pdf, rows, (100, 80))
        chart(pdf, speed_figure(results))
        paragraph(pdf, results["coverage_note"], 9)
        paragraph(pdf, f"Impossible readings (below {settings.MIN_SPEED_KMH} or above {settings.MAX_SPEED_KMH} km/h) "
                       f"are usually tracking mistakes and are left out. WHO recommends 30 km/h where people walk "
                       f"among traffic; it is a recommendation, not the legal limit, so only vehicles over the legal "
                       f"limit are called speeding.", 9)
    elif scene["distance_m"]:
        paragraph(pdf, "No speeds could be measured. " + results["coverage_note"])
    else:
        paragraph(pdf, "Speeds were not measured. Give the distance between line A and line B to measure them.")
    if results["line_tips"]:
        paragraph(pdf, "Line placement: " + " ".join(results["line_tips"]), 9)

    heading(pdf, "Suggested improvements")
    bullets(pdf, results["suggestions"])
    paragraph(pdf, "Suggestions come from simple rules and are a starting point for discussion, not an engineering design.", 9)

    heading(pdf, "How to read this report")
    bullets(pdf, [
        f"All figures are estimates from {duration_label(results['duration_s'])} of video, not a formal traffic survey. "
        "Recording 15-30 minutes at the busiest time of day gives the most reliable figures.",
        "Vehicles are detected with YOLO, an AI model. It can miss vehicles hidden behind others, and it does not "
        "know autorickshaws, which may be counted as another type or missed.",
        "Privacy: only numbers are reported. No faces or number plates are read, every person and vehicle in the "
        "picture is pixelated, and the video is deleted as soon as this report is made.",
    ])
    return bytes(pdf.output())


def photo_report(results, image):
    pdf = start("ChowkCheck - Road Snapshot")
    info_lines(pdf, [("Photo", results["source"]), ("Analysed on", results["created"])])
    heading(pdf, "The road")
    picture(pdf, image, 110)
    heading(pdf, f"Vehicles visible: {results['total']}")
    rows = [["Vehicle type", "Count"]] + [[k, str(n)] for k, n in results["counts"].items()]
    table(pdf, rows, (90, 90))
    paragraph(pdf, "A photo is a snapshot: it shows how many vehicles were on the road at one moment. Direction, "
                   "speed and traffic flow can only be measured from a video.")
    paragraph(pdf, "Privacy: only numbers are reported. Every person and vehicle in the picture is pixelated, and "
                   "the photo is not stored.", 9)
    return bytes(pdf.output())


def build_report(results, image):
    if results["mode"] == "photo":
        return photo_report(results, image)
    return video_report(results, image)
