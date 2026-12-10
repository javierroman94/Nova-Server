"""Linux process metrics; unavailable values are represented by null."""
from pathlib import Path
import os

def process_metrics(pid):
    result={"rss_bytes":None,"cpu_seconds":None}
    if not pid:
        return result
    try:
        base=Path("/proc")/str(int(pid))
        fields=(base/"stat").read_text().rsplit(")",1)[1].split()
        result["cpu_seconds"]=(int(fields[11])+int(fields[12]))/os.sysconf("SC_CLK_TCK")
        for line in (base/"status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                result["rss_bytes"]=int(line.split()[1])*1024
                break
    except (OSError,ValueError,IndexError):
        pass
    return result
