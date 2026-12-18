import argparse
import os
import re
import sys
import pandas as pd
import matplotlib.pyplot as plt

#Add command line arguments
parser = argparse.ArgumentParser("Generate a graph of performance metrics.")
parser.add_argument("result_folder", help="The folderlocation for the results")
args = parser.parse_args()

#Get the path to the results folder
script_dir = os.path.dirname(os.path.abspath(__file__))
results_dir = os.path.join(script_dir, "..", "results")
result_path = os.path.join(results_dir, args.result_folder)
#Folder names are <date>_<time>_detection_<test>_<video nr>
folder_match = re.match(r"\d{8}_\d{6}_detection_(.+)_(\d+)$", args.result_folder)
if not folder_match:
    print("Error: The result folder name is not <date>_<time>_detection_<test>_<video nr>.")
    sys.exit(1)
test_name = folder_match.group(1)
video_nr = folder_match.group(2)
video_name = f"Video {video_nr} ({test_name})"
#Added to the end of every PDF name: _<type of test>_<test>_<video nr>
file_suffix = f"_detection_{test_name}_{video_nr}"
#Get the path of the graph folder
graphs_dir = os.path.join(script_dir, "..", "graphs",args.result_folder)
os.makedirs(graphs_dir, exist_ok=True)

#Check if the result folder exists
print(f"Checking if the result folder exists: {result_path}")

if not os.path.exists(result_path):
    print("Error: The specified result folder does not exist.")
    sys.exit(1)
else:
    print("The specified result folder exists.")

#Read info.txt into a dictionary of key -> value (as text)
info = {}
info_path = os.path.join(result_path, "info.txt")
if os.path.exists(info_path):
    with open(info_path) as f:
        for line in f:
            key, sep, value = line.strip().partition("=")
            if sep:
                info[key] = value

#Keys in info.txt that describe the run rather than the VideoDetector
NOT_SETTINGS = {"test", "video", "video_nr", "video_size", "duration", "geometry",
                "ground_truth", "commit", "samples", "auc"}

#The VideoDetector settings in info.txt, as "key = value"
settings = [f"{key} = {value}" for key, value in info.items()
            if key not in NOT_SETTINGS]
if not settings:
    print("No VideoDetector settings in info.txt, skipping the settings box")

#Number of columns in the settings box below the graph
SETTINGS_COLUMNS = 3

#Writes the VideoDetector settings in a box spanning the width below the
#graph, in columns that are filled one row at a time
def add_settings(ax):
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

#Creates a figure with a graph, and a row for the settings below the graph
#if there are any. Returns the axes of the graph
def create_graph():
    if settings:
        fig = plt.figure(figsize=(10, 7.5))
        grid = fig.add_gridspec(2, 1, height_ratios=[5, 1], hspace=0.3)
        ax = fig.add_subplot(grid[0])
        add_settings(fig.add_subplot(grid[1]))
    else:
        fig, ax = plt.subplots(figsize=(10, 6))
    return ax

#Load in CSV
overlap_data = pd.read_csv(os.path.join(result_path, "overlap.csv"))
success_data = pd.read_csv(os.path.join(result_path, "success.csv"))


#Success plot graph

    #Create graph
ax = create_graph()
ax.plot(success_data["threshold"], success_data["success_rate"], marker="o",
        label=f"Success rate (AUC {info.get('auc', '-')})")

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

#Overlap/Precission/Recall graph

    #Create graph
ax = create_graph()
ax.plot(overlap_data["sample"], overlap_data["overlap"], label=f"Overlap (avg {overlap_data['overlap'].mean():.2f})")
ax.plot(overlap_data["sample"], overlap_data["precision"], label=f"Precision (avg {overlap_data['precision'].mean():.2f})")
ax.plot(overlap_data["sample"], overlap_data["recall"], label=f"Recall (avg {overlap_data['recall'].mean():.2f})")

    #Add titles and labels
ax.set_title(f"{video_name}: Overlap, precision and recall")
ax.set_xlabel("Sample, 10 samples = 1 second")
ax.margins(x=0)
ax.set_xlim(left=0)
ax.set_ylabel("Score")
ax.set_ylim(0, 1.05)
ax.grid(True)
ax.legend()

    #Export
plt.savefig(os.path.join(graphs_dir, f"overlap_precision_recall{file_suffix}.pdf"), bbox_inches="tight")
plt.close()

#Nr of cells count graph
    #Create graph
ax = create_graph()
ax.plot(overlap_data["sample"], overlap_data["cell_rect_count"],
        label=f"Number of cells (avg {overlap_data['cell_rect_count'].mean():.0f})")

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