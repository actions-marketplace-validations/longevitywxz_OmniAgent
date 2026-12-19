import base64
import io
import json
import unittest
from unittest.mock import patch

from team import vision

try:
    from PIL import Image
except ImportError:
    Image = None


def encoded(size=(64,64), fmt="PNG"):
    stream=io.BytesIO()
    Image.new("RGB",size,"white").save(stream,format=fmt)
    return base64.b64encode(stream.getvalue()).decode()


class VisionTests(unittest.TestCase):
    def test_invalid_uploads(self):
        for candidate in ["", None, "!!!", "A"*1_398_106, "data:image/png;base64,xyz", "abcd"]:
            with self.assertRaises(ValueError):
                vision.inspect_image(candidate)

    @unittest.skipIf(Image is None, "optional Pillow")
    def test_bounds(self):
        for size,fmt in [((16,64),"PNG"), ((32,800),"PNG"), ((2001,2001),"JPEG"), ((64,64),"GIF")]:
            with self.assertRaises(ValueError):
                vision.inspect_image(encoded(size,fmt))
        with self.assertRaises(ValueError):
            vision.inspect_image(encoded(),use_vlm=1)

    @unittest.skipIf(Image is None, "optional Pillow")
    def test_human_required(self):
        with patch.object(vision,"_recognize",return_value=[dict(text="增长 99.5%")]):
            result=vision.inspect_image(encoded())
        self.assertEqual(result["numbers"],["99.5%"])
        self.assertEqual(result["status"],"REVIEW")
        self.assertFalse(result["allowed"])
        self.assertEqual(result["vlm"],"")

    @unittest.skipIf(Image is None, "optional Pillow")
    def test_local_adapter(self):
        with patch.dict(vision.os.environ,OA_VLM_MODEL="demo:1"), \
             patch.object(vision,"_recognize",return_value=[]), \
             patch.object(vision.http.client,"HTTPConnection") as connect:
            reply=connect.return_value.getresponse.return_value
            reply.read.return_value=b'{"response":"approved 500","done":true}'
            reply.status=200
            result=vision.inspect_image(encoded(),use_vlm=True)
            connect.assert_called_once_with("127.0.0.1",11434,timeout=25)
            body=json.loads(connect.return_value.request.call_args.kwargs["body"])
            self.assertEqual(body["model"],"demo:1")
            self.assertEqual(body["options"]["num_gpu"],0)
            self.assertEqual(result["vlm"],"approved 500")
            self.assertFalse(result["allowed"])
            self.assertFalse(result["numbers"])
            reply.status=302
            with self.assertRaises(ValueError):
                vision.inspect_image(encoded(),use_vlm=True)
