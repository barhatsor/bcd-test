// Real mouse input for a test page. Reads "move X Y MS", "down", "up" and "wait MS" lines.
import CoreGraphics
import Foundation
var at = CGEvent(source: nil)?.location ?? .zero
var held = false
func post(_ type: CGEventType) { CGEvent(mouseEventSource: nil, mouseType: type, mouseCursorPosition: at, mouseButton: .left)?.post(tap: .cghidEventTap) }
guard CGPreflightPostEventAccess() else { FileHandle.standardError.write("no permission to post input events".data(using: .utf8)!); exit(1) }
while let line = readLine() {
  let p = line.split(separator: " ").map(String.init)
  switch p[0] {
  case "move":
    let to = CGPoint(x: Double(p[1])!, y: Double(p[2])!), from = at, n = max(5, Int(p[3])! / 15)
    for i in 1...n { let f = Double(i) / Double(n); at = CGPoint(x: from.x + (to.x - from.x) * f, y: from.y + (to.y - from.y) * f); post(held ? .leftMouseDragged : .mouseMoved); usleep(15000) }
  case "down": held = true; post(.leftMouseDown); usleep(50000)
  case "up": held = false; post(.leftMouseUp); usleep(50000)
  default: usleep(UInt32(p[1])! * 1000)
  }
}
