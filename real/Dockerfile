FROM debian:bookworm-slim AS build
RUN apt-get update -qq \
 && apt-get install -y -qq --no-install-recommends g++ cmake make >/dev/null \
 && rm -rf /var/lib/apt/lists/*
COPY agent /src/agent
COPY real/worker.cpp /src/real/worker.cpp
# The tests run with memory and undefined-behaviour checks, then again as shipped.
RUN cmake -S /src/agent -B /checked -DSANITIZE=ON >/dev/null \
 && cmake --build /checked -j4 && ctest --test-dir /checked --output-on-failure \
 && cmake -S /src/agent -B /release >/dev/null \
 && cmake --build /release -j4 && ctest --test-dir /release --output-on-failure

FROM debian:bookworm-slim
COPY --from=build /release/agent /release/worker /usr/local/bin/
COPY real/machine.sh /usr/local/bin/machine
CMD ["machine"]
