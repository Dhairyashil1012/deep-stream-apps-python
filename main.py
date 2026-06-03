#!/usr/bin/env python3

import sys
import gi

gi.require_version("Gst", "1.0")

from gi.repository import Gst, GLib


frame_count = 0


# ==================================================
# Decoder Probe
# ==================================================

def decoder_probe(pad, info, user_data):

    global frame_count

    gst_buffer = info.get_buffer()

    if not gst_buffer:
        return Gst.PadProbeReturn.OK

    frame_count += 1

    print(
        f"Decoded Frame {frame_count} "
        f"PTS={gst_buffer.pts}"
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
        "stage-3-decoder"
    )

    source = Gst.ElementFactory.make(
        "filesrc",
        "file-source"
    )

    parser = Gst.ElementFactory.make(
        "h264parse",
        "h264-parser"
    )

    decoder = Gst.ElementFactory.make(
        "nvv4l2decoder",
        "decoder"
    )

    identity = Gst.ElementFactory.make(
        "identity",
        "identity"
    )

    sink = Gst.ElementFactory.make(
        "fakesink",
        "fake-sink"
    )

    if not all([
        source,
        parser,
        decoder,
        identity,
        sink
    ]):
        raise RuntimeError(
            "Failed to create elements"
        )

    source.set_property(
        "location",
        video_path
    )

    pipeline.add(source)
    pipeline.add(parser)
    pipeline.add(decoder)
    pipeline.add(identity)
    pipeline.add(sink)

    source.link(parser)
    parser.link(decoder)
    decoder.link(identity)
    identity.link(sink)

    return pipeline, identity


# ==================================================
# Attach Probe
# ==================================================

def attach_probe(identity):

    pad = identity.get_static_pad(
        "sink"
    )

    if not pad:
        raise RuntimeError(
            "Unable to get identity sink pad"
        )

    pad.add_probe(
        Gst.PadProbeType.BUFFER,
        decoder_probe,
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
            f"Usage: python3 {args[0]} <video_file>"
        )

        sys.exit(1)

    Gst.init(None)

    pipeline, identity = create_pipeline(
        args[1]
    )

    attach_probe(identity)

    start_pipeline(pipeline)


if __name__ == "__main__":

    main(sys.argv)
