import argparse
import os
import re
import sys
import pandas as pd
import matplotlib.pyplot as plt

#Add command line arguments
parser = argparse.ArgumentParser("Generate graphs that compare several detection runs.")
parser.add_argument("test_prefix",
                    help="The letters of the tests to compare, e.g. G draws "
                    "G8, G32, G128 and so on in the same graphs")
args = parser.parse_args()
prefix = args.test_prefix

#Get the path to the results folder
script_dir = os.path.dirname(os.path.abspath(__file__))
results_dir = os.path.join(script_dir, "..", "results")
#Get the path of the graph folder
graphs_dir = os.path.join(script_dir, "..", "graphs", f"multiple_detection_{prefix}")

#Reads info.txt of a result folder into a dictionary of key -> value (as text)
def read_info(result_path):
    info = {}
    info_path = os.path.join(result_path, "info.txt")
    if os.path.exists(info_path):
        with open(info_path) as f:
            for line in f:
                key, sep, value = line.strip().partition("=")
                if sep:
                    info[key] = value
    return info

#Find the runs: folder names are <date>_<time>_detection_<prefix><value>_<video nr>.
#runs[video nr][value] is the run, if a test was run more than once the
#latest one is used, as the folders start with the date
pattern = re.compile(r"\d{8}_\d{6}_detection_" + re.escape(prefix) + r"(\d+)_(\d+)$")
runs = {}
for folder in sorted(os.listdir(results_dir)):
    folder_match = pattern.match(folder)
    if not folder_match:
        continue
    value = int(folder_match.group(1))
    video_nr = int(folder_match.group(2))
    result_path = os.path.join(results_dir, folder)

    if not (os.path.exists(os.path.join(result_path, "overlap.csv")) and
            os.path.exists(os.path.join(result_path, "success.csv"))):
        print(f"Skipping {folder}, it has no overlap.csv or success.csv")
        continue

    runs.setdefault(video_nr, {})[value] = {
        "folder": folder,
        "name": f"{prefix}{value}",
        "info": read_info(result_path),
        "overlap": pd.read_csv(os.path.join(result_path, "overlap.csv")),
        "success": pd.read_csv(os.path.join(result_path, "success.csv")),
    }

if not runs:
    print(f"Error: No detection runs named {prefix}<number> found in {results_dir}")
    sys.exit(1)

os.makedirs(graphs_dir, exist_ok=True)

#Keys in info.txt that describe the run rather than the VideoDetector
NOT_SETTINGS = {"test", "video", "video_nr", "video_size", "duration", "geometry",
                "ground_truth", "commit", "samples", "auc"}

#The VideoDetector settings of the runs, as "key = value". A setting that
#differs between the runs gets all its values, in the order of the runs
def get_settings(video_runs):
    settings = []
    keys = []
    for run in video_runs:
        for key in run["info"]:
            if key not in NOT_SETTINGS and key not in keys:
                keys.append(key)
    for key in keys:
        values = []
        for run in video_runs:
            value = run["info"].get(key, "-")
            if value not in values:
                values.append(value)
        settings.append(f"{key} = {', '.join(values)}")
    return settings

#Number of columns in the settings box below the graph
SETTINGS_COLUMNS = 3

#Writes the VideoDetector settings in a box spanning the width below the
#graph, in columns that are filled one row at a time
def add_settings(ax, settings):
    ax.axis("off")
    rows = [settings[i:i + SETTINGS_COLUMNS]
            for i in range(0, len(settings), SETTINGS_COLUMNS)]
    #Pad every column to its widest entry so the columns line up
    widths = [max(len(row[col]) for row in rows if col < len(row))
              for col in range(len(rows[0]))]
    text = "\n".join("    ".join(entry.ljust(widths[col])
                                 for col, entry in enumerate(row)).rstrip()
                     for row in rows)

    ax.text(0.5, 0.5, "VideoDetector settings\n\n" + text,
            transform=ax.transAxes, ha="center", va="center",
            multialignment="left", family="monospace", fontsize=8,
            bbox=dict(boxstyle="round", facecolor="white", edgecolor="gray"))

#Creates a figure with nr_graphs graphs above each other, and a row for the
#settings below the graphs if there are any. Returns the axes of the graphs
def create_graphs(settings, nr_graphs=1):
    height = 6 * nr_graphs if nr_graphs == 1 else 3.5 * nr_graphs
    if settings:
        fig = plt.figure(figsize=(10, height + 1.5))
        grid = fig.add_gridspec(nr_graphs + 1, 1,
                                height_ratios=[5] * nr_graphs + [1 + nr_graphs // 2],
                                hspace=0.5, top=0.94)
        axes = [fig.add_subplot(grid[i]) for i in range(nr_graphs)]
        add_settings(fig.add_subplot(grid[nr_graphs]), settings)
    else:
        fig = plt.figure(figsize=(10, height))
        grid = fig.add_gridspec(nr_graphs, 1, hspace=0.5, top=0.94)
        axes = [fig.add_subplot(grid[i]) for i in range(nr_graphs)]
    return fig, axes

#One set of graphs per video
for video_nr in sorted(runs):
    #The runs sorted by their value, e.g. G8, G32, G128
    video_runs = [runs[video_nr][value] for value in sorted(runs[video_nr])]
    settings = get_settings(video_runs)
    video_name = f"Video {video_nr} ({', '.join(run['name'] for run in video_runs)})"
    #Added to the end of every PDF name: _<type of test>_<test>_<video nr>
    file_suffix = f"_detection_{prefix}_{video_nr}"
    print(f"Video {video_nr}: {', '.join(run['folder'] for run in video_runs)}")

    #Success plot graph

        #Create graph
    fig, (ax,) = create_graphs(settings)
    for run in video_runs:
        label = run["name"]
        if "auc" in run["info"]:
            label += f" (AUC {run['info']['auc']})"
        ax.plot(run["success"]["threshold"], run["success"]["success_rate"],
                marker="o", label=label)

        #Add titles and labels
    ax.set_title(f"{video_name}: Success plot")
    ax.set_xlabel("Overlap threshold")
    ax.set_ylabel("Success rate")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1.05)
    ax.grid(True)
    ax.legend()

        #Export
    plt.savefig(os.path.join(graphs_dir, f"success_plot{file_suffix}.pdf"), bbox_inches="tight")
    plt.close()

    #Overlap/Precission/Recall graph, one graph for each score so the runs
    #can be told apart

        #Create graph
    fig, axes = create_graphs(settings, 3)
    for ax, column, title in zip(axes, ["overlap", "precision", "recall"],
                                 ["Overlap", "Precision", "Recall"]):
        for run in video_runs:
            ax.plot(run["overlap"]["sample"], run["overlap"][column],
                    label=f"{run['name']} (avg {run['overlap'][column].mean():.2f})")

            #Add titles and labels
        ax.set_title(title)
        ax.set_xlabel("Sample, 10 samples = 1 second")
        ax.margins(x=0)
        ax.set_xlim(left=0)
        ax.set_ylabel("Score")
        ax.set_ylim(0, 1.05)
        ax.grid(True)
        ax.legend(loc="lower right")
    fig.suptitle(f"{video_name}: Overlap, precision and recall")

        #Export
    plt.savefig(os.path.join(graphs_dir, f"overlap_precision_recall{file_suffix}.pdf"), bbox_inches="tight")
    plt.close()

    #Nr of cells count graph

        #Create graph
    fig, (ax,) = create_graphs(settings)
    for run in video_runs:
        ax.plot(run["overlap"]["sample"], run["overlap"]["cell_rect_count"],
                label=f"{run['name']} (avg {run['overlap']['cell_rect_count'].mean():.0f})")

        #Add titles and labels
    ax.set_title(f"{video_name}: Number of cells")
    ax.set_xlabel("Sample, 10 samples = 1 second")
    ax.margins(x=0)
    ax.set_xlim(left=0)
    ax.set_ylabel("Number of rectangles")
    ax.set_ylim(bottom=0)
    ax.grid(True)
    ax.legend()

        #Export
    plt.savefig(os.path.join(graphs_dir, f"cell_plot{file_suffix}.pdf"), bbox_inches="tight")
    plt.close()

print(f"Graphs saved in {os.path.normpath(graphs_dir)}")
