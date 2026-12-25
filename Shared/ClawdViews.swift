import SwiftUI

enum ClawdColor {
    static let body = Color(red: 215 / 255, green: 119 / 255, blue: 87 / 255)
    static let cue = Color(red: 174 / 255, green: 186 / 255, blue: 200 / 255)
    static let amber = Color(red: 242 / 255, green: 184 / 255, blue: 75 / 255)
    static let green = Color(red: 110 / 255, green: 201 / 255, blue: 130 / 255)
    static let red = Color(red: 232 / 255, green: 87 / 255, blue: 74 / 255)
    static let card = Color(red: 0.11, green: 0.11, blue: 0.12)

    static func dot(_ status: ClawdStatus) -> Color {
        switch status {
        case .idle, .done: return green
        case .working: return body
        case .waiting: return amber
        case .sleeping: return cue
        case .offline: return .gray
        case .limit: return red
        }
    }
}

/// All pixels of one kind in a pose, as one path (neighbours in a row are joined so no seams show).
struct PixelShape: Shape {
    let pose: [String]
    let kind: Character

    func path(in rect: CGRect) -> Path {
        let unit = min(rect.width / CGFloat(ClawdArt.columns), rect.height / CGFloat(ClawdArt.rows))
        var path = Path()
        for (y, row) in pose.enumerated() {
            let cells = Array(row)
            var x = 0
            while x < cells.count {
                guard cells[x] == kind else { x += 1; continue }
                let start = x
                while x < cells.count, cells[x] == kind { x += 1 }
                path.addRect(CGRect(x: rect.minX + CGFloat(start) * unit, y: rect.minY + CGFloat(y) * unit,
                                    width: CGFloat(x - start) * unit, height: unit))
            }
        }
        return path
    }
}

/// A claw turned up around the shoulder: two pixels thick, and a little longer the higher it goes.
/// Adapted from crab-runway's turning claw (MIT, commit a2691b3; see THIRD_PARTY_NOTICES.md).
struct ClawShape: Shape {
    let angle: Double

    func path(in rect: CGRect) -> Path {
        let unit = rect.width / CGFloat(ClawdArt.columns)
        let up = sin(angle * .pi / 180), along = cos(angle * .pi / 180)
        let pivot = CGPoint(x: ClawdArt.shoulder.x + 0.3 * up, y: ClawdArt.shoulder.y + up)
        let corners = [(-1.2 * along, -1.0), (2.2 + 1.6 * up, -1.0), (2.2 + 1.6 * up, 1.0), (-1.2 * along, 1.0)]
        var path = Path()
        path.addLines(corners.map { out, side in
            CGPoint(x: (pivot.x + out * along + side * up) * unit, y: (pivot.y - out * up + side * along) * unit)
        })
        path.closeSubpath()
        return path
    }
}

/// Clawd at `unit` points per pixel. Thirds of a point stay sharp on a 3x screen.
struct ClawdFigure: View {
    let status: ClawdStatus
    let unit: CGFloat
    var pose = 0
    var beat = 0

    var body: some View {
        let pose = ClawdArt.pose(status, pose)
        ZStack {
            layer(pose, "o", ClawdColor.body)
            if let angle = ClawdArt.claw(status, beat: beat) {
                ClawShape(angle: angle).fill(ClawdColor.body)
            }
            layer(pose, "e", .black)
            layer(pose, "s", ClawdColor.cue)
            layer(pose, "a", ClawdColor.amber)
            layer(pose, "r", ClawdColor.red)
        }
        .frame(width: unit * CGFloat(ClawdArt.columns), height: unit * CGFloat(ClawdArt.rows))
        .opacity(status == .offline ? 0.45 : 1)
        .accessibilityLabel("Clawd，\(status.label)")
    }

    private func layer(_ pose: [String], _ kind: Character, _ color: Color) -> some View {
        PixelShape(pose: pose, kind: kind).fill(color, style: FillStyle(antialiased: false))
    }
}

struct StatusDot: View {
    let status: ClawdStatus
    var size: CGFloat = 8

    var body: some View {
        Circle().fill(ClawdColor.dot(status)).frame(width: size, height: size)
    }
}

struct QuotaBar: View {
    let name: String
    let percent: Int

    var body: some View {
        HStack(spacing: 6) {
            Text(name).frame(width: 20, alignment: .leading)
            ZStack(alignment: .leading) {
                Capsule().fill(Color.white.opacity(0.18))
                Capsule().fill(percent >= 80 ? ClawdColor.amber : ClawdColor.body)
                    .frame(width: 90 * CGFloat(min(max(percent, 0), 100)) / 100)
            }
            .frame(width: 90, height: 5)
            Text("\(percent)%").monospacedDigit()
        }
        .font(.system(size: 11, weight: .medium))
        .foregroundColor(.white.opacity(0.75))
    }
}

/// Clawd on the left, the words and the usage on the right: the open island and the lock-screen card.
struct ClawdCard: View {
    let status: ClawdStatus
    let action: ClawdAction
    let hat: Bool
    let fiveHour: Int?
    let sevenDay: Int?
    let side: CGFloat
    var moves = true

    var body: some View {
        HStack(spacing: 12) {
            ClawdActor(action: action, hat: hat, side: side, moves: moves)
            VStack(alignment: .leading, spacing: 5) {
                HStack(spacing: 6) {
                    StatusDot(status: status, size: 7)
                    Text("Claude Code").font(.system(size: 12)).foregroundColor(.white.opacity(0.6))
                }
                Text(status.line).font(.system(size: 17, weight: .semibold)).foregroundColor(.white)
                    .lineLimit(1).minimumScaleFactor(0.7)
                if let fiveHour { QuotaBar(name: "5h", percent: fiveHour) }
                if let sevenDay { QuotaBar(name: "7d", percent: sevenDay) }
            }
            Spacer(minLength: 0)
        }
    }
}
