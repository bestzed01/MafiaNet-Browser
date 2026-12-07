# WebSocket protocol notes

WebSocket is standardized in RFC 6455. It begins as an HTTP/1.1 request and switches protocols using an Upgrade handshake.

## Handshake accept value

The browser sends a random `Sec-WebSocket-Key`. The server concatenates that key with the fixed WebSocket GUID, computes SHA-1, and Base64-encodes the digest. The result is returned as `Sec-WebSocket-Accept` in the `101 Switching Protocols` response. This proves both sides followed the WebSocket handshake procedure; it is not authentication or encryption.

## Frame structure

The first two bytes contain FIN/opcode and MASK/payload-length. Length values 0–125 are inline; 126 means a following 16-bit length; 127 means a following 64-bit length. A client frame includes a four-byte masking key. Each payload byte is XORed with `mask[index % 4]`. Server frames are not masked.

This implementation supports text (0x1), close (0x8), ping (0x9) and pong (0xA). It requires complete, unfragmented frames and caps payloads at 64 KiB. `recv_exact` is important because TCP may split one WebSocket frame across multiple reads.

## JSON application messages

The WebSocket text payload is UTF-8 JSON. Example:

```json
{"type":"join","name":"Said","room":"SEJONG"}
```

The `type` field selects the application operation. Server messages include `joined`, `lobby`, `state`, `chat`, `event`, `private`, `error` and `game_over`.

## References

- RFC 6455 — The WebSocket Protocol: https://www.rfc-editor.org/rfc/rfc6455
- RFC 9112 — HTTP/1.1: https://www.rfc-editor.org/rfc/rfc9112
