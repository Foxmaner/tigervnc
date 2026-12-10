import argparse
import os
import re
import sys
import pandas as pd
import matplotlib.pyplot as plt

#Add command line arguments
parser = argparse.ArgumentParser("Generate a graph of performance metrics.")
parser.add_argument("result_folder", help="The folderlocation for the results")
parser.add_argument("--baseline", help="The baseline result folder to compare with. "
                    "Defaults to the latest <date>_<time>_performance_<test>_<video nr>_baseline "
                    "folder of the same video")
args = parser.parse_args()

#Get the path to the results folder
script_dir = os.path.dirname(os.path.abspath(__file__))
results_dir = os.path.join(script_dir, "..", "results")
result_path = os.path.join(results_dir, args.result_folder)
#Folder names are <date>_<time>_performance_<test>_<video nr>[_baseline]
folder_match = re.match(r"\d{8}_\d{6}_performance_(.+)_(\d+)(_baseline)?$", args.result_folder)
if not folder_match:
    print("Error: The result folder name is not <date>_<time>_performance_<test>_<video nr>[_baseline].")
    sys.exit(1)
test_name = folder_match.group(1)
video_nr = folder_match.group(2)
video_name = f"Video {video_nr} ({test_name})"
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

#Keys in info.txt that describe the run rather than the VideoDetector.
#Everything else, e.g. settings added by hand, is shown as a setting
NOT_SETTINGS = {"test", "video", "video_nr", "video_size", "duration", "geometry",
                "sample_interval_s", "cores", "xvnc_args", "commit",
                "samples", "cpu_avg_percent", "cpu_max_percent",
                "cpu_time_s", "rss_avg_mib", "rss_max_mib", "rss_peak_mib"}

#The VideoDetector settings in info.txt, as "key = value"
settings = [f"{key} = {value}" for key, value in info.items()
            if key not in NOT_SETTINGS]

#Number of columns in the settings box below the graphs
SETTINGS_COLUMNS = 3

#Writes the VideoDetector settings in a box spanning the width below the
#graphs, in columns that are filled one row at a time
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

#Load in CSV
performance_data = pd.read_csv(os.path.join(result_path, "performance.csv"))

#Find the baseline run of the same video, the latest one unless one is given
def find_baseline():
    if args.baseline:
        return args.baseline
    #Any test name, the folders start with the date so the last one is the latest
    pattern = re.compile(r"\d{8}_\d{6}_performance_.+_" + video_nr + r"_baseline$")
    baselines = sorted(folder for folder in os.listdir(results_dir)
                       if pattern.match(folder) and folder != args.result_folder)
    return baselines[-1] if baselines else None

baseline_folder = find_baseline()
baseline_data = None
if baseline_folder is None:
    print(f"No baseline run found for video {video_nr}, plotting without baseline")
else:
    baseline_csv = os.path.join(results_dir, baseline_folder, "performance.csv")
    if not os.path.exists(baseline_csv):
        print(f"Error: The baseline {baseline_csv} does not exist.")
        sys.exit(1)
    print(f"Comparing with the baseline {baseline_folder}")
    baseline_data = pd.read_csv(baseline_csv)

#1 s rolling average of a CSV column, indexed by time
def rolling_average(data, column):
    series = pd.Series(data[column].values,
                       index=pd.to_timedelta(data["time"], unit="s"))
    return series.rolling("1s").mean()

#CPU performance

cpu_rolling = rolling_average(performance_data, "cpu_percent")

    #Create graph, with a row for the settings below the graphs if there are any
if settings:
    fig = plt.figure(figsize=(14, 6.5))
    grid = fig.add_gridspec(2, 2, height_ratios=[5, 1], hspace=0.3)
    ax_cpu = fig.add_subplot(grid[0, 0])
    ax_mem = fig.add_subplot(grid[0, 1])
    ax_settings = fig.add_subplot(grid[1, :])
else:
    print("No VideoDetector settings in info.txt, skipping the settings box")
    fig, (ax_cpu, ax_mem) = plt.subplots(1, 2, figsize=(14, 5))


ax_cpu.plot(performance_data["time"], performance_data["cpu_percent"], alpha=0.3, label="Raw")
ax_cpu.plot(performance_data["time"], cpu_rolling, label="1 s rolling average")
cpu_avg = performance_data["cpu_percent"].mean()
ax_cpu.axhline(cpu_avg, color="red", linestyle="--", label=f"Average: {cpu_avg:.1f} %")
if baseline_data is not None:
    ax_cpu.plot(baseline_data["time"], rolling_average(baseline_data, "cpu_percent"),
                color="gray", label="Baseline, 1 s rolling average")
    baseline_cpu_avg = baseline_data["cpu_percent"].mean()
    ax_cpu.axhline(baseline_cpu_avg, color="gray", linestyle="--",
                   label=f"Baseline average: {baseline_cpu_avg:.1f} %")
ax_cpu.legend()


ax_mem.plot(performance_data["time"], performance_data["rss_mib"], label="Raw")
mem_max = performance_data["rss_mib"].max()
mem_avg = performance_data["rss_mib"].mean()
ax_mem.axhline(mem_avg, color="red", linestyle="--", label=f"Average: {mem_avg:.1f} MiB")
if baseline_data is not None:
    ax_mem.plot(baseline_data["time"], baseline_data["rss_mib"],
                color="gray", label="Baseline")
    baseline_mem_avg = baseline_data["rss_mib"].mean()
    ax_mem.axhline(baseline_mem_avg, color="gray", linestyle="--",
                   label=f"Baseline average: {baseline_mem_avg:.1f} MiB")
    mem_max = max(mem_max, baseline_data["rss_mib"].max())
ax_mem.set_ylim(0, mem_max * 1.5)
ax_mem.legend()

    #Add titles and labels
fig.suptitle(f"{video_name}: CPU and memory usage")

ax_cpu.set_title("CPU usage")
ax_cpu.set_xlabel("Time (s)")
ax_cpu.set_ylabel("CPU (%)")
ax_cpu.set_ylim(bottom=0)
ax_cpu.grid(True)

ax_mem.set_title("Memory usage (RSS)")
ax_mem.set_xlabel("Time (s)")
ax_mem.set_ylabel("RSS (MiB)")
ax_mem.grid(True)

if settings:
    add_settings(ax_settings)

    #Export
plt.savefig(os.path.join(graphs_dir, "cpu_memory.pdf"), bbox_inches="tight")
plt.close()