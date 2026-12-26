"""A WebRTC peer that marks its audio with two contributing sources, like a conference mixer. A check posts its offer to /peer and gets the answer."""
import asyncio, threading
from aiortc import RTCPeerConnection, RTCSessionDescription, rtp
from aiortc.mediastreams import AudioStreamTrack
SOURCES = [0x11223344, 0x55667788]
serialize = rtp.RtpPacket.serialize
def marked(self, *a, **k): self.csrc = SOURCES; return serialize(self, *a, **k)
rtp.RtpPacket.serialize = marked
loop, peers = asyncio.new_event_loop(), []
threading.Thread(target=loop.run_forever, daemon=True).start()

async def connect(offer):
    p = RTCPeerConnection(); peers.append(p); await p.setRemoteDescription(RTCSessionDescription(offer['sdp'], offer['type'])); p.addTrack(AudioStreamTrack())
    await p.setLocalDescription(await p.createAnswer()); return {'sdp': p.localDescription.sdp, 'type': p.localDescription.type, 'sources': SOURCES}

def answer(offer): return asyncio.run_coroutine_threadsafe(connect(offer), loop).result(20)
