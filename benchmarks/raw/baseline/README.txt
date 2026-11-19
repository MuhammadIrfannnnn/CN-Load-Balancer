BASELINE BENCHMARK RECORD

Purpose:
Compare the performance of our Python Load Balancer, HAProxy, and Nginx.

Environment:
- Dedicated Docker Load Generator
- Tool: wrk
- Threads: 2
- Connections: 4
- Duration: 60 seconds per run
- Repetitions: 3 per proxy
- Network emulation: Disabled (no netem delay or packet loss)

Proxy endpoints:
- Python Load Balancer: http://10.10.1.2:8080/
- HAProxy: http://10.10.1.3:8080/
- Nginx: http://10.10.1.4:8080/

Important:
These are preliminary baseline averages recorded from earlier terminal results.
The original complete raw terminal outputs were not saved at that time.
Do not represent these averages as original raw logs.

The new benchmark process will preserve raw output for every run.
