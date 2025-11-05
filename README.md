# SurfaceInsights

A local-first real estate listing parser that extracts room dimensions, computes surface areas, and provides clean data visualization.

## Features

- Parse French and English listings (traditional or tabular format)
- Extract room names, dimensions, and floor levels
- Calculate total areas, livable space, and per-floor breakdowns
- Local SQLite storage for session management
- Clean Streamlit UI

## Installation

```bash
git clone https://github.com/ximemira/SurfaceInsights.git
cd SurfaceInsights
pip install -r requirements.txt
```

## Usage

```bash
streamlit run surfaceinsights.py
```

Open browser at `http://localhost:8501`

## Supported Formats

**Traditional (line-by-line):**
```
Salon 15 x 20 pi - RDC
Cuisine 12 x 14 pi
Chambre 14 x 16 pi - 2e niveau
```

**Tabular (with tabs, from Excel/MLS):**
```
Level	Room	Imperial Dimens.
GF	Bedroom	14.7 X 14 ft
2	Living room	15.8 X 18.5 ft
```

**Single-column (paste from web tables):**
```
Level
Room
Imperial Dimens.
Metric Dimens.
Floor Covering
GF
Bedroom
14.7 X 14 ft
4.45 X 4.27 m
```
*When you copy a table from a website/PDF and each cell becomes a separate line*

## Tech Stack

- Python 3.8+
- Streamlit
- SQLite3
- Pandas

## License

MIT License

