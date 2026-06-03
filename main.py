#!/usr/bin/env python3

import sys
import os
import gi

gi.require_version("Gst", "1.0")

from gi.repository import Gst, GLib

import pyds

from common.platform_info import PlatformInfo
from common.bus_call import bus_call


PGIE_CLASS_ID_VEHICLE = 0
PGIE_CLASS_ID_BICYCLE = 1
PGIE_CLASS_ID_PERSON = 2
PGIE_CLASS_ID_ROADSIGN = 3

MUXER_BATCH_TIMEOUT_USEC = 33000


def osd_sink_pad_buffer_probe(
    pad,
    info,
    user_data
):

    gst_buffer = info.get_buffer()

    if not gst_buffer:
        return Gst.PadProbeReturn.OK

    batch_meta = \
        pyds.gst_buffer_get_nvds_batch_meta(
            hash(gst_buffer)
        )

    l_frame = batch_meta.frame_meta_list

    while l_frame:

        frame_meta = \
            pyds.NvDsFrameMeta.cast(
                l_frame.data
            )

        obj_counter = {
            PGIE_CLASS_ID_VEHICLE: 0,
            PGIE_CLASS_ID_PERSON: 0,
            PGIE_CLASS_ID_BICYCLE: 0,
            PGIE_CLASS_ID_ROADSIGN: 0
        }

        l_obj = frame_meta.obj_meta_list

        while l_obj:

            obj_meta = \
                pyds.NvDsObjectMeta.cast(
                    l_obj.data
                )

            obj_counter[
                obj_meta.class_id
            ] += 1

            obj_meta.rect_params.border_color.set(
                0.0,
                0.0,
                1.0,
                0.8
            )

            try:
                l_obj = l_obj.next
            except:
                break

        display_meta = \
            pyds.nvds_acquire_display_meta_from_pool(
                batch_meta
            )

        display_meta.num_labels = 1

        text_params = \
            display_meta.text_params[0]

        text_params.display_text = (
            f"Frame={frame_meta.frame_num} "
            f"Objects={frame_meta.num_obj_meta} "
            f"Vehicle={obj_counter[0]} "
            f"Person={obj_counter[2]}"
        )

        text_params.x_offset = 10
        text_params.y_offset = 12

        text_params.font_params.font_name = "Serif"
        text_params.font_params.font_size = 10

        text_params.font_params.font_color.set(
            1.0,
            1.0,
            1.0,
            1.0
        )

        text_params.set_bg_clr = 1

        text_params.text_bg_clr.set(
            0.0,
            0.0,
            0.0,
            1.0
        )

        pyds.nvds_add_display_meta_to_frame(
            frame_meta,
            display_meta
        )

        try:
            l_frame = l_frame.next
        except:
            break

    return Gst.PadProbeReturn.OK



def create_pipeline(video_path):

    platform_info = PlatformInfo()

    pipeline = Gst.Pipeline.new(
        "deepstream-test1"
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
        "pgie"
    )

    nvvidconv = Gst.ElementFactory.make(
        "nvvideoconvert",
        "convertor"
    )

    nvosd = Gst.ElementFactory.make(
        "nvdsosd",
        "nvosd"
    )

    if platform_info.is_integrated_gpu():

        sink = Gst.ElementFactory.make(
            "nv3dsink",
            "sink"
        )

    else:

        sink = Gst.ElementFactory.make(
            "nveglglessink",
            "sink"
        )

    source.set_property(
        "location",
        video_path
    )

    streammux.set_property(
        "batch-size",
        1
    )

    if os.environ.get(
        "USE_NEW_NVSTREAMMUX"
    ) != "yes":

        streammux.set_property(
            "width",
            1920
        )

        streammux.set_property(
            "height",
            1080
        )

        streammux.set_property(
            "batched-push-timeout",
            MUXER_BATCH_TIMEOUT_USEC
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
    pipeline.add(nvvidconv)
    pipeline.add(nvosd)
    pipeline.add(sink)

    source.link(parser)
    parser.link(decoder)

    sinkpad = streammux.request_pad_simple(
        "sink_0"
    )

    srcpad = decoder.get_static_pad(
        "src"
    )

    srcpad.link(sinkpad)

    streammux.link(pgie)
    pgie.link(nvvidconv)
    nvvidconv.link(nvosd)
    nvosd.link(sink)

    return pipeline, nvosd



def attach_probe(nvosd):

    osd_sink_pad = nvosd.get_static_pad(
        "sink"
    )

    osd_sink_pad.add_probe(
        Gst.PadProbeType.BUFFER,
        osd_sink_pad_buffer_probe,
        None
    )




def start_pipeline(pipeline):

    loop = GLib.MainLoop()

    bus = pipeline.get_bus()

    bus.add_signal_watch()

    bus.connect(
        "message",
        bus_call,
        loop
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



def main(args):

    if len(args) != 2:

        print(
            f"Usage: python3 {args[0]} <video_file>"
        )

        sys.exit(1)

    Gst.init(None)

    pipeline, nvosd = create_pipeline(
        args[1]
    )

    attach_probe(nvosd)

    start_pipeline(pipeline)


if __name__ == "__main__":

    main(sys.argv)
