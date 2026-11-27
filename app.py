import contextlib
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import streamlit as st

import analyse
import mapping
import overlay
import pipeline
import privacy
import report
import settings
from measures.crossings import cross
from scene import Scene

VIDEO_TYPES = ["mp4", "mov", "avi", "mkv", "m4v"]
IMAGE_TYPES = ["jpg", "jpeg", "png", "webp", "bmp"]
STRIDES = {"Every frame (most accurate)": 1, "Every 2nd frame (faster)": 2, "Every 3rd frame (fastest)": 3}
ONE_WAY = "Divided road or one-way street"
TWO_WAY = "Two-way road (no divider)"
PRIVACY_TEXT = """
- ChowkCheck only counts and measures. It never reads faces or number plates.
- An uploaded video is held in memory and in one temporary file only while it is analysed, then deleted,
  even if the analysis fails. A file you analyse by its path on this computer is never copied or changed.
- The report contains numbers and one picture in which every person and vehicle is pixelated.
- Usage statistics of Streamlit and Ultralytics are switched off. The optional satellite map loads its
  images from Esri, which can see which area of the map you are looking at.
"""

st.set_page_config(page_title="ChowkCheck", page_icon=":vertical_traffic_light:", layout="wide")


@st.cache_resource
def photo_model():
    return analyse.load_model()


@contextlib.contextmanager
def source_path(source):
    if source["path"]:
        yield source["path"]
    else:
        with privacy.temporary_copy(source["data"], source["suffix"]) as path:
            yield path


def pick_source(confirmed):
    uploaded = st.file_uploader("Upload a video or a photo of the road", type=VIDEO_TYPES + IMAGE_TYPES,
                                disabled=not confirmed)
    with st.expander("Running ChowkCheck on your own computer? Analyse a file without uploading it"):
        local = st.text_input("Full path of a video or photo on this computer", placeholder=r"C:\Videos\road.mp4",
                              disabled=not confirmed)
    if uploaded is not None:
        return {"id": uploaded.file_id, "name": uploaded.name, "suffix": Path(uploaded.name).suffix.lower(),
                "data": uploaded.getvalue(), "path": None}
    if local.strip():
        path = Path(local.strip().strip('"'))
        if not path.is_file():
            st.error("No file was found at that path.")
            return None
        return {"id": f"{path}|{path.stat().st_mtime}", "name": path.name, "suffix": path.suffix.lower(),
                "data": None, "path": str(path)}
    return None


def video_info(source):
    cache = st.session_state.setdefault("video_info", {})
    if source["id"] not in cache:
        with source_path(source) as path:
            info = analyse.video_info(path)
        cache.clear()
        cache[source["id"]] = info
    return cache[source["id"]]


def line_sliders(name, vertical, width, height, fraction, key):
    first, second = st.columns(2)
    if vertical:
        start = first.slider(f"{name}: left end", 0, height - 1, int(height * fraction), key=f"{key}_1")
        end = second.slider(f"{name}: right end", 0, height - 1, int(height * fraction), key=f"{key}_2")
        return ((0, start), (width - 1, end))
    start = first.slider(f"{name}: top end", 0, width - 1, int(width * fraction), key=f"{key}_1")
    end = second.slider(f"{name}: bottom end", 0, width - 1, int(width * fraction), key=f"{key}_2")
    return ((start, 0), (end, height - 1))


def centre_sliders(vertical, width, height):
    first, second = st.columns(2)
    if vertical:
        top = first.slider("Centre line: top end", 0, width - 1, width // 2, key="centre_1")
        bottom = second.slider("Centre line: bottom end", 0, width - 1, width // 2, key="centre_2")
        return ((top, 0), (bottom, height - 1))
    left = first.slider("Centre line: left end", 0, height - 1, height // 2, key="centre_1")
    right = second.slider("Centre line: right end", 0, height - 1, height // 2, key="centre_2")
    return ((0, left), (width - 1, right))


def position(line, vertical):
    (x1, y1), (x2, y2) = line
    return (y1 + y2) / 2 if vertical else (x1 + x2) / 2


def use_map_distance(value):
    st.session_state["distance"] = value
    st.session_state["distance_from_map"] = value


def setup_scene(info):
    width, height = info["width"], info["height"]
    preview_column, controls = st.columns([3, 2], gap="large")
    with controls:
        road = st.radio("Type of road", [ONE_WAY, TWO_WAY], key="road")
        two_way = road == TWO_WAY
        flow = st.radio("Which way does traffic move on the screen?", ["Up and down", "Left and right"],
                        key="flow", horizontal=True)
        vertical = flow == "Up and down"
        names = ("Upper line", "Lower line") if vertical else ("Left line", "Right line")
        st.caption("Put both lines across the whole road, through landmarks you can also find on a map.")
        line_1 = line_sliders(names[0], vertical, width, height, 0.35, "line1")
        line_2 = line_sliders(names[1], vertical, width, height, 0.7, "line2")
        first, second = sorted((line_1, line_2), key=lambda line: position(line, vertical))
        centre = side = halves = None
        if two_way:
            line_a, line_b = first, second
            labels = ("Line A", "Line B")
            centre = centre_sliders(vertical, width, height)
            (cx1, cy1), (cx2, cy2) = centre
            middle = ((cx1 + cx2) / 2, (cy1 + cy2) / 2)
            if vertical:
                probe = (middle[0] - width * 0.1, middle[1])
                half_names = ("Left half (blue)", "Right half (orange)")
                question = "Which half has traffic moving down the screen?"
            else:
                probe = (middle[0], middle[1] - height * 0.1)
                half_names = ("Upper half (blue)", "Lower half (orange)")
                question = "Which half has traffic moving left to right?"
            probe_side = cross(centre, probe) >= 0
            halves = (overlay.BLUE, overlay.ORANGE) if probe_side else (overlay.ORANGE, overlay.BLUE)
            answer = st.radio(question, ["Work it out from the traffic", *half_names], key="half")
            if answer != "Work it out from the traffic":
                side = probe_side if answer == half_names[0] else not probe_side
            st.caption("In India traffic keeps left. Working it out from the traffic assumes most drivers follow "
                       "the rules; check the result in the report.")
        else:
            options = ["Down the screen", "Up the screen"] if vertical else ["Left to right", "Right to left"]
            way = st.radio("Correct direction of traffic", options, key="way", horizontal=True)
            line_a, line_b = (first, second) if way == options[0] else (second, first)
            labels = ("A (enter)", "B (exit)")

        st.session_state.setdefault("distance", 0.0)
        distance = st.number_input("Distance between the two lines in metres (0 = don't measure speeds)",
                                   min_value=0.0, step=0.5, key="distance")
        limit = st.number_input("Legal speed limit of this road in km/h (0 = unknown)", min_value=0.0, step=5.0,
                                key="limit")
        recorded = st.text_input("Time the video starts, e.g. 08:30 (optional)", key="recorded")
        stride = STRIDES[st.selectbox("Analysis speed", list(STRIDES), key="stride")]

    preview = overlay.draw_scene(info["first_frame"], line_a, line_b, centre, labels, halves)
    preview_column.image(preview, channels="BGR", width="stretch",
                         caption=f"First frame, {width} x {height} pixels. Traffic is counted at line A.")

    if st.toggle("Measure the distance between the lines on a satellite map"):
        measured = mapping.distance_picker("map")
        if measured:
            st.success(f"Distance between the two landmarks: {measured:.1f} m")
            st.button(f"Use {measured:.1f} m", on_click=use_map_distance, args=(measured,))

    from_map = st.session_state.get("distance_from_map")
    method = "map" if distance and from_map is not None and abs(distance - from_map) < 1e-9 else "typed"
    try:
        scene = Scene(line_a=line_a, line_b=line_b, road_type="two_way" if two_way else "one_way",
                      centre_line=centre, a_to_b_side=side, distance_m=distance or None,
                      distance_method=method if distance else "unknown", speed_limit_kmh=limit or None,
                      recorded_at=recorded.strip() or None)
    except ValueError as error:
        st.error(str(error))
        return None, stride
    return scene, stride


def run_video(source, scene, stride):
    bar = st.progress(0.0, text="Analysing the video...")

    def update(fraction):
        bar.progress(fraction, text=f"Analysing the video... {fraction:.0%}")

    try:
        with source_path(source) as path:
            results, image, _ = pipeline.analyse_video(path, scene, stride=stride, progress=update,
                                                       source_name=source["name"])
    except ValueError as error:
        bar.empty()
        st.error(str(error))
        return
    bar.empty()
    st.session_state["result"] = {"id": source["id"], "scene": scene.to_dict(), "results": results,
                                  "image": image, "pdf": report.build_report(results, image)}


def show_video_results(stored, scene):
    results, image = stored["results"], stored["image"]
    volume, wrong, speed, score = results["volume"], results["wrong"], results["speed_summary"], results["rating"]
    if scene is not None and scene.to_dict() != stored["scene"]:
        st.info("The settings have changed since this analysis. Analyse the video again to update the results.")
    st.header(f"Safety rating: {score['rating']} / 10")
    cells = st.columns(4)
    cells[0].metric("Vehicles counted", volume["total"])
    cells[1].metric("Vehicles per hour (estimate)", f"{volume['per_hour']:,}" if volume["per_hour"] is not None else "-")
    title = "Wrong-way vehicles" if wrong["kind"] == "wrong-way" else "Wrong-side vehicles"
    share = f"{wrong['total'] / volume['total']:.1%} of vehicles counted" if volume["total"] else None
    cells[2].metric(title, wrong["total"], help=share)
    cells[3].metric("Median speed", f"{speed['median']:.1f} km/h" if speed["count"] else "Not measured",
                    help=f"Measured for {speed['count']} of {volume['total']} vehicles counted")
    for tip in results["line_tips"]:
        st.warning(f"Line placement: {tip} Then analyse again.")

    picture, details = st.columns([3, 2], gap="large")
    if image is not None:
        picture.image(image, channels="BGR", width="stretch", caption="People and vehicles are pixelated.")
    with details:
        st.subheader("Rating breakdown")
        st.table(pd.DataFrame([
            ["Speed", score["speed_note"], f"{score['speed_points']} of {score['speed_max']}"],
            [title.replace(" vehicles", " driving"), score["wrong_note"], f"{score['wrong_points']} of {score['wrong_max']}"],
        ], columns=["Factor", "What was measured", "Points lost"]))
        st.subheader("Suggested improvements")
        for item in results["suggestions"]:
            st.markdown(f"- {item}")
        if results["a_to_b_side_inferred"]:
            st.caption("The direction of each half of the road was worked out from the traffic. Check it in the picture.")

    st.subheader("Traffic volume")
    counts = pd.DataFrame(list(results["counts"].items()), columns=["Vehicle type", "Count"])
    first, second = st.columns([1, 2], gap="large")
    first.dataframe(counts, hide_index=True, width="stretch")
    if results["peak"]:
        first.write(f"Busiest period: {results['peak']} ({volume['peak_count']} vehicles)")
    if volume["total"]:
        second.pyplot(report.volume_figure(results), clear_figure=True)

    st.subheader("Speeds")
    if speed["count"]:
        first, second = st.columns([1, 2], gap="large")
        rows = [["Vehicles measured", speed["count"]], ["Average", f"{speed['average']:.1f} km/h"],
                ["Median", f"{speed['median']:.1f} km/h"], ["Fastest", f"{speed['max']:.1f} km/h"],
                [f"Faster than {settings.WHO_LIMIT_KMH} km/h (WHO)", f"{speed['over_who']} ({speed['over_who_share']:.0%})"]]
        if speed["over_limit"] is not None:
            rows.append(["Speeding (over the legal limit)", f"{speed['over_limit']} ({speed['over_limit_share']:.0%})"])
        first.table(pd.DataFrame(rows, columns=["Measure", "Value"]).astype(str))
        second.pyplot(report.speed_figure(results), clear_figure=True)
        st.caption(results["coverage_note"])
    elif results["scene"]["distance_m"]:
        st.write("No speeds could be measured: " + results["coverage_note"])
    else:
        st.write("Not measured. Enter the distance between the two lines to measure speeds.")

    stem = Path(results["source"]).stem
    first, second = st.columns(2)
    first.download_button("Download the PDF report", stored["pdf"], file_name=f"{stem}_report.pdf",
                          mime="application/pdf", type="primary", width="stretch")
    second.download_button("Download per-vehicle results (CSV)",
                           pd.DataFrame(results["vehicles"]).to_csv(index=False).encode("utf-8"),
                           file_name=f"{stem}_vehicles.csv", mime="text/csv", width="stretch")


def show_photo(source):
    stored = st.session_state.get("photo")
    if not stored or stored["id"] != source["id"]:
        data = source["data"] if source["data"] is not None else Path(source["path"]).read_bytes()
        image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        if image is None:
            st.error("This photo could not be read.")
            return
        with st.spinner("Counting vehicles..."):
            results, shown = pipeline.analyse_photo(photo_model(), image, source["name"])
        stored = {"id": source["id"], "results": results, "image": shown, "pdf": report.build_report(results, shown)}
        st.session_state["photo"] = stored
    results = stored["results"]
    st.header(f"Vehicles visible: {results['total']}")
    picture, details = st.columns([3, 2], gap="large")
    picture.image(stored["image"], channels="BGR", width="stretch", caption="People and vehicles are pixelated.")
    details.dataframe(pd.DataFrame(list(results["counts"].items()), columns=["Vehicle type", "Count"]),
                      hide_index=True, width="stretch")
    details.info("A photo is a snapshot of one moment. Direction, speed and traffic flow need a video.")
    details.download_button("Download the PDF report", stored["pdf"],
                            file_name=f"{Path(results['source']).stem}_snapshot.pdf", mime="application/pdf",
                            type="primary")


def main():
    st.title("ChowkCheck")
    st.write("Road safety reports from a video or photo of your street: traffic volume, wrong-way driving, "
             "speeds and a 1-10 safety rating, ready to share with your society, the municipal corporation "
             "or the traffic police.")
    with st.expander("Privacy: what happens to your video"):
        st.markdown(PRIVACY_TEXT)
    confirmed = st.checkbox("I filmed a public road, not private property, and I won't use ChowkCheck to identify anyone.")
    source = pick_source(confirmed)
    if not confirmed:
        st.info("Tick the box above to start.")
        return
    if source is None:
        st.info("Upload a video (for the full report) or a photo (for a quick vehicle count).")
        return
    kind = source["suffix"].lstrip(".")
    if kind in IMAGE_TYPES:
        show_photo(source)
        return
    if kind not in VIDEO_TYPES:
        st.error("ChowkCheck can read videos (mp4, mov, avi, mkv) and photos (jpg, png).")
        return
    try:
        info = video_info(source)
    except ValueError as error:
        st.error(str(error))
        return

    st.subheader("1. Set up the scene")
    scene, stride = setup_scene(info)
    st.subheader("2. Analyse")
    if info["duration"]:
        st.caption(f"Video length: {info['duration'] / 60:.1f} minutes. A 15-30 minute video at the busiest time "
                   f"of day gives the most reliable figures.")
    if st.button("Analyse the video", type="primary", disabled=scene is None):
        run_video(source, scene, stride)
    stored = st.session_state.get("result")
    if stored and stored["id"] == source["id"]:
        st.subheader("3. Results")
        show_video_results(stored, scene)


main()
