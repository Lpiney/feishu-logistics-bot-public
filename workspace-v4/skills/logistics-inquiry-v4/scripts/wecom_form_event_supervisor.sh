#!/bin/sh
# Keep the public-form Bitable event listener to one durable local process.
set -eu

workspace_root=${V4_WORKSPACE_ROOT:?Set V4_WORKSPACE_ROOT to the workspace-v4 directory.}
runtime_dir=${V4_RUNTIME_DIR:-/tmp/feishu-logistics-bot}
pid_file="$runtime_dir/wecom-form-event-listener.pid"
log_file="$runtime_dir/wecom-form-event-listener.log"
listener=skills/logistics-inquiry-v4/scripts/wecom_form_event_listener.py

mkdir -p "$runtime_dir"

if [ -r "$pid_file" ] && kill -0 "$(cat "$pid_file")" 2>/dev/null; then
    exit 0
fi

cd "$workspace_root"
nohup /usr/bin/python3 "$listener" >> "$log_file" 2>&1 &
echo "$!" > "$pid_file"
