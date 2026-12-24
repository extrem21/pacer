#!/bin/sh
# One simulated machine: a worker that runs jobs, and the agent that watches it.
trap 'kill $agent $worker 2>/dev/null; wait; exit 0' TERM INT
agent "$SCHEDULER_HOST" "$AGENT_PORT" "$(hostname)" 500 &
agent=$!
worker "$SCHEDULER_HOST" "$WORKER_PORT" "$(hostname)" &
worker=$!
wait $worker
kill $agent 2>/dev/null
