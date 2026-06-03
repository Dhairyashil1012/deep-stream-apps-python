#!/usr/bin/env python3

import sys
import gi

gi.require_version("Gst", "1.0")

from gi.repository import Gst, GLib


buffer_count = 0


# ==================================================
# Probe Function
# ==================================================

def source_probe(pad, info, user_data):

    global buffer_count

    gst_buffer = info.get_buffer()

    if not gst_buffer:
        return Gst.PadProbeReturn.OK

    buffer_count += 1

    print(
        f"Buffer {buffer_count} "
        f"Size={gst_buffer.get_size()} bytes"
    )

    return Gst.PadProbeReturn.OK


# ==================================================
# Bus Callback
# ==================================================

def bus_call(bus, message, loop):

    msg_type = message.type

    if msg_type == Gst.MessageType.EOS:

        print("\nEnd Of Stream")
        loop.quit()

    elif msg_type == Gst.MessageType.ERROR:

        err, debug = message.parse_error()

        print("\nERROR :", err)
        print("DEBUG :", debug)

        loop.quit()

    return True


# ==================================================
# Create Pipeline
# ==================================================

def create_pipeline(video_path):

    pipeline = Gst.Pipeline.new(
        "stage-1-filesrc"
    )

    source = Gst.ElementFactory.make(
        "filesrc",
        "file-source"
    )

    sink = Gst.ElementFactory.make(
        "fakesink",
        "fake-sink"
    )

    if not source or not sink:
        raise RuntimeError(
            "Unable to create elements"
        )

    source.set_property(
        "location",
        video_path
    )

    pipeline.add(source)
    pipeline.add(sink)

    source.link(sink)

    return pipeline, source


# ==================================================
# Attach Probe
# ==================================================

def attach_probe(source):

    src_pad = source.get_static_pad(
        "src"
    )

    if not src_pad:
        raise RuntimeError(
            "Unable to get source pad"
        )

    src_pad.add_probe(
        Gst.PadProbeType.BUFFER,
        source_probe,
        None
    )


# ==================================================
# Start Pipeline
# ==================================================

def start_pipeline(pipeline):

    loop = GLib.MainLoop()

    bus = pipeline.get_bus()

    bus.add_signal_watch()

    bus.connect(
        "message",
        bus_call,
        loop
    )

    print("\nStarting Pipeline...\n")

    pipeline.set_state(
        Gst.State.PLAYING
    )

    try:
        loop.run()

    except KeyboardInterrupt:
        pass

    pipeline.set_state(
        Gst.State.NULL
    )


# ==================================================
# Main
# ==================================================

def main(args):

    if len(args) != 2:

        print(
            f"Usage: python3 {args[0]} <file>"
        )

        sys.exit(1)

    Gst.init(None)

    pipeline, source = create_pipeline(
        args[1]
    )

    attach_probe(source)

    start_pipeline(pipeline)


if __name__ == "__main__":

    main(sys.argv)