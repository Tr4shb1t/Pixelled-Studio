"""Desktop Pico transport only. No live network connections."""
import http.client
from unittest import TestCase
from unittest.mock import Mock, patch

from studio import PicoConnection


class TransportTests(TestCase):
    def test_one_write_preserves_wire_bytes(self):
        for method,path,data in [
                ("GET","/api/status",None),
                ("POST","/admin/status",b""),
                ("POST","/mcp",b'{"method":"ping"}'),
                ("POST","/admin/chunk/x/0",bytes(range(256))*12)]:
            headers = {"Authorization":"Bearer fixture","X-Signature":"fixture"}
            def writes(cls):
                sock = Mock()
                with patch("socket.create_connection",return_value=sock):
                    conn = cls("localhost",18808)
                    conn.request(method,path,data,headers)
                    conn.close()
                return [call.args[0] for call in sock.sendall.call_args_list]
            self.assertEqual(writes(PicoConnection),[b"".join(writes(http.client.HTTPConnection))])

    def test_invalid_headers_send_nothing(self):
        with patch("socket.create_connection") as connect:
            conn = PicoConnection("localhost")
            with self.assertRaises(ValueError):
                conn.request("POST","/mcp",b"{}",{"X-Test":"a\r\nb"})
            connect.assert_not_called()
