#!/usr/bin/env python3

import sys
import gi

gi.require_version("Gst", "1.0")

from gi.repository import Gst, GLib

import pyds


# ==================================================
# Inference Probe
# ==================================================

def inference_probe(pad, info, user_data):

    gst_buffer = info.get_buffer()

    if not gst_buffer:
        return Gst.PadProbeReturn.OK

    batch_meta = pyds.gst_buffer_get_nvds_batch_meta(
        hash(gst_buffer)
    )

    if not batch_meta:
        return Gst.PadProbeReturn.OK

    l_frame = batch_meta.frame_meta_list

    while l_frame is not None:

        try:

            frame_meta = pyds.NvDsFrameMeta.cast(
                l_frame.data
            )

        except StopIteration:

            break

        print(
            f"Frame {frame_meta.frame_num} "
            f"-> Objects = "
            f"{frame_meta.num_obj_meta}"
        )

        try:

            l_frame = l_frame.next

        except StopIteration:

            break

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
        "stage-5-nvinfer"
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

    streammux = Gst.ElementFactory.make(
        "nvstreammux",
        "streammux"
    )

    pgie = Gst.ElementFactory.make(
        "nvinfer",
        "primary-inference"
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
        streammux,
        pgie,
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

    streammux.set_property(
        "batch-size",
        1
    )

    streammux.set_property(
        "width",
        1280
    )

    streammux.set_property(
        "height",
        720
    )

    pgie.set_property(
        "config-file-path",
        "dstest1_pgie_config.txt"
    )

    pipeline.add(source)
    pipeline.add(parser)
    pipeline.add(decoder)
    pipeline.add(streammux)
    pipeline.add(pgie)
    pipeline.add(identity)
    pipeline.add(sink)

    source.link(parser)

    parser.link(decoder)

    sinkpad = streammux.request_pad_simple(
        "sink_0"
    )

    if not sinkpad:
        raise RuntimeError(
            "Unable to get streammux sink pad"
        )

    srcpad = decoder.get_static_pad(
        "src"
    )

    if not srcpad:
        raise RuntimeError(
            "Unable to get decoder src pad"
        )

    srcpad.link(sinkpad)

    streammux.link(pgie)

    pgie.link(identity)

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
        inference_probe,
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

    print(
        "\nStarting Pipeline...\n"
    )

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

    video_path = args[1]

    Gst.init(None)

    pipeline, identity = create_pipeline(
        video_path
    )

    attach_probe(identity)

    start_pipeline(pipeline)


if __name__ == "__main__":

    main(sys.argv)
