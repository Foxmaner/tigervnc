import argparse
import os
import re
import sys
import pandas as pd
import matplotlib.pyplot as plt

#Add command line arguments
parser = argparse.ArgumentParser("Generate graphs that compare several performance runs.")
parser.add_argument("test_prefix",
                    help="The letters of the tests to compare, e.g. G draws "
                    "G8, G32, G128 and so on in the same graphs")
parser.add_argument("--baseline", help="The baseline result folder to compare with. "
                    "Defaults to the latest <date>_<time>_performance_<test>_<video nr>_baseline "
                    "folder of each video")
args = parser.parse_args()
prefix = args.test_prefix

#Get the path to the results folder
script_dir = os.path.dirname(os.path.abspath(__file__))
results_dir = os.path.join(script_dir, "..", "results")
#Get the path of the graph folder
graphs_dir = os.path.join(script_dir, "..", "graphs", f"multiple_performance_{prefix}")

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

#Find the runs: folder names are <date>_<time>_performance_<prefix><value>_<video nr>.
#runs[video nr][value] is the run, if a test was run more than once the
#latest one is used, as the folders start with the date
pattern = re.compile(r"\d{8}_\d{6}_performance_" + re.escape(prefix) + r"(\d+)_(\d+)$")
runs = {}
for folder in sorted(os.listdir(results_dir)):
    folder_match = pattern.match(folder)
    if not folder_match:
        continue
    value = int(folder_match.group(1))
    video_nr = int(folder_match.group(2))
    result_path = os.path.join(results_dir, folder)

    if not os.path.exists(os.path.join(result_path, "performance.csv")):
        print(f"Skipping {folder}, it has no performance.csv")
        continue

    runs.setdefault(video_nr, {})[value] = {
        "folder": folder,
        "name": f"{prefix}{value}",
        "info": read_info(result_path),
        "data": pd.read_csv(os.path.join(result_path, "performance.csv")),
    }

if not runs:
    print(f"Error: No performance runs named {prefix}<number> found in {results_dir}")
    sys.exit(1)

os.makedirs(graphs_dir, exist_ok=True)

#Keys in info.txt that describe the run rather than the VideoDetector.
#Everything else, e.g. settings added by hand, is shown as a setting
NOT_SETTINGS = {"test", "video", "video_nr", "video_size", "duration", "geometry",
                "sample_interval_s", "cores", "xvnc_args", "commit",
                "samples", "cpu_avg_percent", "cpu_max_percent",
                "cpu_time_s", "rss_avg_mib", "rss_max_mib", "rss_peak_mib"}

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

#Number of columns in the settings box below the graphs
SETTINGS_COLUMNS = 3

#Writes the VideoDetector settings in a box spanning the width below the
#graphs, in columns that are filled one row at a time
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

#Find the baseline run of a video, the latest one unless one is given
def find_baseline(video_nr):
    if args.baseline:
        return args.baseline
    #Any test name, the folders start with the date so the last one is the latest
    pattern = re.compile(r"\d{8}_\d{6}_performance_.+_" + str(video_nr) + r"_baseline$")
    baselines = sorted(folder for folder in os.listdir(results_dir)
                       if pattern.match(folder))
    return baselines[-1] if baselines else None

#1 s rolling average of a CSV column, indexed by time
def rolling_average(data, column):
    series = pd.Series(data[column].values,
                       index=pd.to_timedelta(data["time"], unit="s"))
    return series.rolling("1s").mean()

#One graph per video
for video_nr in sorted(runs):
    #The runs sorted by their value, e.g. G8, G32, G128
    video_runs = [runs[video_nr][value] for value in sorted(runs[video_nr])]
    settings = get_settings(video_runs)
    video_name = f"Video {video_nr} ({', '.join(run['name'] for run in video_runs)})"
    #Added to the end of every PDF name: _<type of test>_<test>_<video nr>
    file_suffix = f"_performance_{prefix}_{video_nr}"
    print(f"Video {video_nr}: {', '.join(run['folder'] for run in video_runs)}")

    baseline_folder = find_baseline(video_nr)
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

        #Create graph, with a row for the settings below the graphs if there are any
    if settings:
        fig = plt.figure(figsize=(14, 6.5))
        grid = fig.add_gridspec(2, 2, height_ratios=[5, 1], hspace=0.3)
        ax_cpu = fig.add_subplot(grid[0, 0])
        ax_mem = fig.add_subplot(grid[0, 1])
        add_settings(fig.add_subplot(grid[1, :]), settings)
    else:
        print("No VideoDetector settings in info.txt, skipping the settings box")
        fig, (ax_cpu, ax_mem) = plt.subplots(1, 2, figsize=(14, 5))

    #CPU performance, 1 s rolling average of every run with its average in the legend
    if baseline_data is not None:
        baseline_cpu_avg = baseline_data["cpu_percent"].mean()
        ax_cpu.plot(baseline_data["time"], rolling_average(baseline_data, "cpu_percent"),
                    color="gray", label=f"Baseline (avg {baseline_cpu_avg:.1f} %)")
    for run in video_runs:
        cpu_avg = run["data"]["cpu_percent"].mean()
        ax_cpu.plot(run["data"]["time"], rolling_average(run["data"], "cpu_percent"),
                    label=f"{run['name']} (avg {cpu_avg:.1f} %)")
    ax_cpu.legend()

    #Memory usage of every run with its average in the legend
    if baseline_data is not None:
        baseline_mem_avg = baseline_data["rss_mib"].mean()
        ax_mem.plot(baseline_data["time"], baseline_data["rss_mib"],
                    color="gray", label=f"Baseline (avg {baseline_mem_avg:.1f} MiB)")
    for run in video_runs:
        mem_avg = run["data"]["rss_mib"].mean()
        ax_mem.plot(run["data"]["time"], run["data"]["rss_mib"],
                    label=f"{run['name']} (avg {mem_avg:.1f} MiB)")
    ax_mem.legend()

        #Add titles and labels
    fig.suptitle(f"{video_name}: CPU and memory usage")

    ax_cpu.set_title("CPU usage, 1 s rolling average")
    ax_cpu.set_xlabel("Time (s)")
    ax_cpu.margins(x=0)
    ax_cpu.set_xlim(left=0)
    ax_cpu.set_ylabel("CPU (%)")
    ax_cpu.grid(True)

    ax_mem.set_title("Memory usage (RSS)")
    ax_mem.set_xlabel("Time (s)")
    ax_mem.margins(x=0)
    ax_mem.set_xlim(left=0)
    ax_mem.set_ylabel("RSS (MiB)")
    ax_mem.grid(True)

        #Export
    plt.savefig(os.path.join(graphs_dir, f"cpu_memory{file_suffix}.pdf"), bbox_inches="tight")
    plt.close()

print(f"Graphs saved in {os.path.normpath(graphs_dir)}")
