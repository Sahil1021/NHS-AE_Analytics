"""Draw 4-hour performance by NHS region and make a map file for Power BI."""
import json

import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

from settings import OUTPUT_FOLDER, PROJECT_FOLDER, REFERENCE_FOLDER, get_engine

BLUES = LinearSegmentedColormap.from_list("blues", ["#cce3fd", "#338ced", "#0e3d7e"])

# Label positions in metres, for regions where the middle is too crowded
LABEL_POSITIONS = {"London": (668000, 192000), "South East": (505000, 128000)}

QUERY = """
SELECT
    region_name,
    100.0 * (1 - SUM(breaches_all)::NUMERIC   / SUM(attendances_all))   AS performance_all,
    100.0 * (1 - SUM(breaches_type1)::NUMERIC / SUM(attendances_type1)) AS performance_type1
FROM v_region_month
WHERE month_start > (SELECT MAX(month_start) FROM dim_month) - INTERVAL '12 months'
GROUP BY region_name
"""


def read_regions():
    """Return the region boundaries, with a simple name column."""
    regions = gpd.read_file(REFERENCE_FOLDER / "nhs_regions.geojson")
    regions = regions.rename(columns={"NHSER24NM": "region_name", "NHSER24CD": "region_code"})
    return regions[["region_name", "region_code", "geometry"]]


def join_performance(regions, performance):
    """Attach the performance figures to the shapes and check none are missing."""
    joined = regions.merge(performance, on="region_name", how="outer", indicator=True)
    if not (joined["_merge"] == "both").all():
        raise ValueError("Region names do not match between the map and the data")
    return joined.drop(columns="_merge")


def draw_map(joined, period):
    """Save two maps side by side: all A&E types, and Type 1 only."""
    # EPSG:27700 is the British National Grid, which gives England its usual shape
    joined = joined.to_crs(epsg=27700)
    figure, axes = plt.subplots(1, 2, figsize=(13, 7.5), layout="constrained")

    panels = [("performance_all", "All A&E types"), ("performance_type1", "Type 1 (major A&E)")]
    for axis, (column, title) in zip(axes, panels):
        low, high = joined[column].min(), joined[column].max()
        joined.plot(column=column, cmap=BLUES, vmin=low, vmax=high, ax=axis,
                    edgecolor="white", linewidth=1.5)
        for row in joined.itertuples():
            point = row.geometry.representative_point()
            value = getattr(row, column)
            label_position = LABEL_POSITIONS.get(row.region_name, (point.x, point.y))
            axis.annotate(f"{row.region_name}\n{value:.1f}%", (point.x, point.y),
                          xytext=label_position, ha="center", va="center",
                          fontsize=9, color="#191919",
                          arrowprops={"arrowstyle": "-", "color": "#191919"}
                          if row.region_name == "London" else None,
                          bbox={"boxstyle": "round,pad=0.25", "facecolor": "white",
                                "edgecolor": "none", "alpha": 0.85})
        axis.set_title(title, color="#191919")
        axis.set_xlim(80000, 720000)
        axis.set_axis_off()

    figure.suptitle(f"Patients seen within 4 hours by NHS region, {period}",
                    fontweight="bold", color="#191919")
    figure.supxlabel("Darker means more patients seen within 4 hours. Each map has its own "
                     "colour scale. Sources: NHS England, ONS.", color="#666666", fontsize=9)
    figure.savefig(OUTPUT_FOLDER / "region_map.png", dpi=150, bbox_inches="tight")
    plt.close(figure)


def save_topojson(regions):
    """Save the shapes as TopoJSON, the format the Power BI shape map reads."""
    arcs = []
    shapes = []
    for row in regions.itertuples():
        polygons = []
        # explode() turns one shape with several parts (islands) into a list of parts
        for polygon in gpd.GeoSeries([row.geometry]).explode():
            rings = []
            for ring in [polygon.exterior, *polygon.interiors]:
                arcs.append([[round(x, 5), round(y, 5)] for x, y in ring.coords])
                rings.append([len(arcs) - 1])
            polygons.append(rings)
        shapes.append({"type": "MultiPolygon", "arcs": polygons,
                       "properties": {"region_name": row.region_name}})

    topology = {"type": "Topology", "arcs": arcs,
                "objects": {"nhs_regions": {"type": "GeometryCollection", "geometries": shapes}}}
    path = PROJECT_FOLDER / "powerbi" / "nhs_regions.topojson"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(topology), encoding="utf-8")


def main():
    OUTPUT_FOLDER.mkdir(exist_ok=True)
    engine = get_engine()
    performance = pd.read_sql(QUERY, engine)
    last = pd.read_sql("SELECT MAX(month_start) AS m FROM dim_month", engine,
                       parse_dates=["m"])["m"].iloc[0]
    first = last - pd.DateOffset(months=11)
    period = f"{first:%B %Y} to {last:%B %Y}"

    regions = read_regions()
    draw_map(join_performance(regions, performance), period)
    save_topojson(regions)
    print(performance.sort_values("performance_all", ascending=False).round(1).to_string(index=False))


if __name__ == "__main__":
    main()
