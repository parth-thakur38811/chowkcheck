# ChowkCheck

Road safety reports from a phone video or photo of your street.

Film a road for a few minutes, and ChowkCheck counts the traffic, spots wrong-way and wrong-side
driving, measures speeds and rates the road from 1 to 10. The result is a PDF you can share with your
housing society, the municipal corporation or the traffic police.

## What it measures

| Measure | How |
|---|---|
| Traffic volume | Every vehicle is counted once, when it crosses line A, by type (car, motorcycle, bus, truck, bicycle). Also vehicles per hour and the busiest period. |
| Wrong-way driving | Divided roads and one-way streets: a vehicle that crosses line B before line A. |
| Wrong-side driving | Two-way roads: a vehicle travelling against its half of the road for at least 70% of the way between the lines, so overtaking is not counted. |
| Speed | Distance between the two lines divided by the time between crossings. Vehicles faster than WHO's recommended 30 km/h are reported separately from speeding, which only uses a legal limit you enter. |
| Safety rating | Starts at 10 and loses up to 5 points for speed and up to 4 for wrong-way driving, never below 1. The report shows the breakdown. |
| Suggestions | Simple rules, for example speed breakers and signs where speeding is common. |

A photo gives a snapshot count of the vehicles visible at one moment. Direction, speed and flow need a video.

## Quick start (Windows)

1. Install Python 3.10 or newer.
2. In this folder, create an environment and install the libraries:
   ```
   python -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   ```
3. Optional, for an NVIDIA graphics card (much faster):
   ```
   .venv\Scripts\python -m pip install --force-reinstall torch torchvision --index-url https://download.pytorch.org/whl/cu130
   ```
4. Double-click `start_app.bat`, or run `.venv\Scripts\python -m streamlit run app.py`.
   The app opens at http://localhost:8501. The YOLO model downloads once on first use.

## Using the app

1. Tick the confirmation box, then upload a video or type the path of a video on this computer.
   Typing a path is better for long videos: the file is analysed where it is and never copied.
2. Set up the scene on the first frame: the road type, which way traffic moves, and two lines across the
   road through landmarks you can also find on a map. On a two-way road, also set the centre line.
3. Enter the distance between the lines, or measure it by clicking the two landmarks on the satellite map.
4. Click **Analyse the video**, then download the PDF report or the per-vehicle CSV.

## Command line

```
python cli.py road.jpg
python cli.py road.mp4 --scene scenes/road.json --distance 20 --limit 50 --recorded-at 08:30 --csv
```

Reports are saved in `output/`. A scene file holds the lines for one video:

```json
{
  "line_a": [[0, 420], [892, 420]],
  "line_b": [[0, 150], [892, 150]],
  "road_type": "one_way",
  "distance_m": 15
}
```

Put line A where traffic going the correct way enters and line B where it leaves. For a two-way road,
add `"road_type": "two_way"`, a `"centre_line"`, and `"a_to_b_side"`: `true`, `false` or `"auto"` to
work it out from the traffic.

## Privacy

- Only numbers are reported. Faces and number plates are never read.
- Every person and vehicle in the report's picture is pixelated.
- An uploaded video exists only in memory and one temporary file during the analysis, and the file is
  deleted even if the analysis fails.
- Usage statistics of Streamlit and Ultralytics are switched off.
- The satellite map loads images from Esri, which can see which area of the map is being viewed.

## Accuracy and limits

- Figures from a short video are estimates. Film 15-30 minutes from a high, steady spot in daylight, at
  the busiest time of day.
- Speeds are only as accurate as the distance between the lines. Use landmarks clearly visible from above.
- YOLO can miss vehicles hidden behind others. It does not know autorickshaws, which may be counted as
  another type or missed.
- The rating is an indicator for discussion, not an official road safety audit.

## Project layout

| File | Job |
|---|---|
| `app.py` | Streamlit web page |
| `cli.py` | Command-line version |
| `analyse.py` | Runs YOLO detection and tracking |
| `pipeline.py` | Turns tracks into results |
| `measures/crossings.py` | Line crossings, counts, wrong-way, speeds, traffic volume |
| `measures/zones.py` | Two-way roads: halves, wrong-side driving |
| `measures/rating.py` | Safety rating and suggestions |
| `report.py` | PDF report and charts |
| `privacy.py` | Pixelation and guaranteed deletion |
| `overlay.py` | Drawing lines and boxes |
| `mapping.py` | Satellite-map distance picker |
| `scene.py` | Scene settings and validation |
| `settings.py` | Thresholds and limits |

Run the tests with `python -m pytest`.

## Credits

Vehicle detection and tracking: [Ultralytics YOLO](https://docs.ultralytics.com/). Satellite imagery: Esri
World Imagery. Speed guidance: WHO, *Streets for Life*. This codebase was written with the help of Claude,
an AI assistant.

## Licence

AGPL-3.0, the same licence as Ultralytics YOLO.
