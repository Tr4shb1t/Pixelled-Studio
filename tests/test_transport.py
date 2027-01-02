"""Desktop Pico transport only. No live network connections."""
import http.client
from unittest import TestCase
from unittest.mock import Mock, patch

from studio import Panel, PicoConnection


class TransportTests(TestCase):
    def test_ota_chunk_budget(self):
        for free,block in [(18000,1024),(None,1024),(78000,3072)]:
            panel=Panel("127.0.0.1","unused")
            body=bytes(range(256))*13
            with patch("studio.package",return_value={"test.mpy":body}), \
                 patch.object(panel,"sign",return_value={"free":free}) as sign:
                panel.upload(b"")
            writes=sign.call_args_list[1:-1]
            self.assertEqual([a.args for a in writes],
                [("/admin/chunk/test.mpy/"+str(i),body[i:i+block]) for i in range(0,len(body),block)])

    def test_only_new_mcp_connection_pauses_before_sending(self):
        for path in ("/mcp", "/api/status", "/admin/status", "/admin/chunk/x/0"):
            events = []
            sock = Mock()
            sock.sendall.side_effect = lambda data: events.append("write")
            def connect(*args, **kwargs):
                events.append("connected")
                return sock
            with patch("socket.create_connection", side_effect=connect), \
                 patch("studio.time.sleep", side_effect=events.append):
                conn = PicoConnection("localhost", 18808)
                conn.request("POST", path, b"{}")
                conn.close()
            expected = ["connected", 0.040, "write"] if path == "/mcp" else ["connected", "write"]
            self.assertEqual(events, expected, path)

    def test_failed_mcp_connect_does_not_wait_or_retry(self):
        with patch("socket.create_connection", side_effect=OSError) as connect, \
             patch("studio.time.sleep") as sleep:
            conn = PicoConnection("localhost", 18808)
            with self.assertRaises(OSError):
                conn.request("POST", "/mcp", b"{}")
            connect.assert_called_once()
            sleep.assert_not_called()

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


class LocalServerTests(TestCase):
    def test_idle_socket_and_live_during_write(self):
        import socket
        import threading
        import studio

        with studio.HTTPServer(("127.0.0.1", 0), studio.Handler) as server, \
                patch.object(studio, "HOST", "127.0.0.1:"+str(server.server_port)):
            server.panel = Mock()
            server.panel.request.return_value = {"fps":60}
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            idle = socket.create_connection(server.server_address)

            def poll():
                conn = http.client.HTTPConnection(*server.server_address, timeout=2)
                try:
                    conn.request("GET", "/api/status", headers={"X-Studio":"1","X-Studio-Live":"1"})
                    response = conn.getresponse()
                    response.read()
                    return response.status
                finally:
                    conn.close()

            try:
                self.assertEqual(poll(), 200)
                with server.panel_lock:
                    self.assertEqual(poll(), 503)
                server.panel.request.assert_called_once_with("/api/status", timeout=1.5)
            finally:
                idle.close()
                server.shutdown()
                worker.join(timeout=3)


class RestartRelayTests(TestCase):
    def test_signed_once_on_expert_path(self):
        import studio
        import threading
        with studio.HTTPServer(("127.0.0.1",0),studio.Handler) as server, \
             patch.object(studio,"HOST","127.0.0.1:"+str(server.server_port)):
            server.panel=Mock()
            server.panel.sign.return_value={"restarting":True}
            worker=threading.Thread(target=server.serve_forever,daemon=True)
            worker.start()
            def send(origin):
                conn=http.client.HTTPConnection(*server.server_address,timeout=2)
                try:
                    conn.request("POST","/admin/restart",body=b"",headers={"Origin":origin,"X-Studio":"1"})
                    response=conn.getresponse()
                    return response.status,response.read()
                finally:
                    conn.close()
            try:
                self.assertEqual(send("http://different.invalid")[0],403)
                server.panel.sign.assert_not_called()
                status,body=send("http://"+studio.HOST)
                self.assertEqual(status,200)
                self.assertEqual(body,b'{"restarting": true}')
                server.panel.sign.assert_called_once_with("/admin/restart",b"")
            finally:
                server.shutdown()
                worker.join()
