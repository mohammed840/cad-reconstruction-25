FROM debian:bookworm-slim AS converter
RUN apt-get update && apt-get install -y --no-install-recommends build-essential ca-certificates curl xz-utils python3
WORKDIR /src
RUN curl -fsSL https://ftp.gnu.org/gnu/libredwg/libredwg-0.13.3.tar.xz | tar -xJ --strip-components=1 \
    && CFLAGS="-O1" ./configure --disable-shared --enable-static --disable-bindings --disable-docs --disable-werror \
    && make -j2 -C src && make -j2 -C programs dxf2dwg dwg2dxf

RUN make -C examples dwgadd

FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libxrender1 libcairo2 \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir cadquery==2.8.0 ezdxf cairosvg pillow
COPY --from=converter /src/examples/dwgadd /src/programs/dxf2dwg /src/programs/dwg2dxf /usr/local/bin/
WORKDIR /app
COPY part.png /app/input/part.png
COPY export_views.py /app/export_views.py
RUN mkdir -p /logs/artifacts && chmod 1777 /logs/artifacts

RUN apt-get update && apt-get install -y --no-install-recommends libopengl0 libegl1 libgomp1 libxkbcommon0 libfontconfig1 libgfortran5 libharfbuzz0b libusb-1.0-0 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir open3d==0.20.0 pymeshlab==2025.7.post1 trimesh==4.9.0 manifold3d==3.5.5

RUN chmod 1777 /app

COPY draw.py /app/draw.py
RUN chmod 1777 /app
COPY render_view.py /app/render_view.py
RUN apt-get update && apt-get install -y --no-install-recommends fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
