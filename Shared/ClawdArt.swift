import Foundation

/// What Clawd is showing. The raw values are what a server will send later.
enum ClawdStatus: String, Codable, Hashable, CaseIterable, Identifiable {
    case idle, working, waiting, done, sleeping, offline, limit

    var id: String { rawValue }

    var label: String {
        switch self {
        case .idle: return "发呆"
        case .working: return "干活"
        case .waiting: return "等你"
        case .done: return "完成"
        case .sleeping: return "睡觉"
        case .offline: return "掉线"
        case .limit: return "额度"
        }
    }

    var line: String {
        switch self {
        case .idle: return "在发呆，随时可以开工"
        case .working: return "在干活…"
        case .waiting: return "在等你回话！"
        case .done: return "做完啦！"
        case .sleeping: return "睡着了"
        case .offline: return "连不上电脑"
        case .limit: return "额度快用完了，哼"
        }
    }

    /// The big animations that fit this status; one of them is picked each time it starts.
    var actions: [ClawdAction] {
        switch self {
        case .idle: return [.butterfly]
        case .working: return [.typing, .reading, .tea]
        case .waiting: return [.waving]
        case .done: return [.hopping]
        case .sleeping: return [.sleeping]
        case .offline: return [.gloomy]
        case .limit: return [.sulking]
        }
    }
}

/// The big animations: eight frames each in Clawd.xcassets, drawn by tools/big_poses.py.
enum ClawdAction: String, Codable, Hashable, CaseIterable {
    case typing, waving, hopping, reading, tea, butterfly, sleeping, gloomy, sulking
}

/// One stretch of the two-second loop: which pose is shown, from when, for how long (at most one second).
struct ClawdBeat {
    let pose: Int
    let start: Double
    let length: Double
}

/// The small Clawd for the closed island, 19 × 15 square pixels per pose.
/// o = body, e = eye, s = grey cue, a = amber cue, r = red cue, . = empty.
/// Clawd's shape follows art/clawd.json in code-with-clawd (one terminal cell = 2 × 4 pixels here).
enum ClawdArt {
    static let columns = 19
    static let rows = 15

    static func pose(_ status: ClawdStatus, _ index: Int = 0) -> [String] {
        poses[status]?[index] ?? []
    }

    static func beats(_ status: ClawdStatus) -> [ClawdBeat] {
        // Beats stay well under a second: a window cannot be longer than that, and it needs room to overlap the next.
        func even(_ poses: Int...) -> [ClawdBeat] {
            let length = 2 / Double(poses.count)
            return poses.enumerated().map { ClawdBeat(pose: $1, start: Double($0) * length, length: length) }
        }
        switch status {
        case .idle: return [ClawdBeat(pose: 0, start: 0, length: 0.9), ClawdBeat(pose: 0, start: 0.9, length: 0.85),
                            ClawdBeat(pose: 1, start: 1.75, length: 0.25)]
        case .working: return even(0, 1, 2, 3)
        case .waiting: return even(0, 0, 0, 0)
        case .done: return even(0, 1, 0, 1)
        case .sleeping: return even(0, 0, 1, 1)
        case .offline: return []
        case .limit: return even(0, 1, 0, 1)
        }
    }

    /// The waving claw while waiting: how far it is turned up from level, in degrees, beat by beat. The whole claw
    /// turns as one block, like the big Clawd's; built from pixels it looked like a long arm.
    static func claw(_ status: ClawdStatus, beat: Int) -> Double? {
        status == .waiting ? [60, 15, 60, 15][beat % 4] : nil
    }

    /// Where that claw joins the body, in pixels.
    static let shoulder = (x: 16.0, y: 10.0)

    static let poses: [ClawdStatus: [[String]]] = [
        .idle: [
            [
                "...................",
                "...................",
                "...................",
                "...................",
                "...................",
                "...ooooooooooooo...",
                "...ooooooooooooo...",
                "...ooeoooooooeoo...",
                "...ooeoooooooeoo...",
                ".ooooooooooooooooo.",
                ".ooooooooooooooooo.",
                "...ooooooooooooo...",
                "...ooooooooooooo...",
                "...o.o.......o.o...",
                "...o.o.......o.o...",
            ],
            [
                "...................",
                "...................",
                "...................",
                "...................",
                "...................",
                "...ooooooooooooo...",
                "...ooooooooooooo...",
                "...ooooooooooooo...",
                "...oeeooooooeeoo...",
                ".ooooooooooooooooo.",
                ".ooooooooooooooooo.",
                "...ooooooooooooo...",
                "...ooooooooooooo...",
                "...o.o.......o.o...",
                "...o.o.......o.o...",
            ],
        ],
        .working: [
            [
                "...................",
                "...................",
                ".....ss............",
                ".....ss............",
                "...................",
                "...ooooooooooooo...",
                "...ooooooooooooo...",
                "...ooeoooooooeoo...",
                ".ooooeoooooooeoo...",
                ".ooooooooooooooooo.",
                "...ooooooooooooooo.",
                "...ooooooooooooo...",
                "...ooooooooooooo...",
                "...o.o.......o.o...",
                "...o.o.......o.o...",
            ],
            [
                "...................",
                "...................",
                ".....ss..ss........",
                ".....ss..ss........",
                "...................",
                "...ooooooooooooo...",
                "...ooooooooooooo...",
                "...ooeoooooooeoo...",
                "...ooeoooooooeoooo.",
                ".ooooooooooooooooo.",
                ".ooooooooooooooo...",
                "...ooooooooooooo...",
                "...ooooooooooooo...",
                "...o.o.......o.o...",
                "...o.o.......o.o...",
            ],
            [
                "...................",
                "...................",
                ".....ss..ss..ss....",
                ".....ss..ss..ss....",
                "...................",
                "...ooooooooooooo...",
                "...ooooooooooooo...",
                "...ooeoooooooeoo...",
                ".ooooeoooooooeoo...",
                ".ooooooooooooooooo.",
                "...ooooooooooooooo.",
                "...ooooooooooooo...",
                "...ooooooooooooo...",
                "...o.o.......o.o...",
                "...o.o.......o.o...",
            ],
            [
                "...................",
                "...................",
                ".....ss..ss..ss....",
                ".....ss..ss..ss....",
                "...................",
                "...ooooooooooooo...",
                "...ooooooooooooo...",
                "...ooeoooooooeoo...",
                "...ooeoooooooeoooo.",
                ".ooooooooooooooooo.",
                ".ooooooooooooooo...",
                "...ooooooooooooo...",
                "...ooooooooooooo...",
                "...o.o.......o.o...",
                "...o.o.......o.o...",
            ],
        ],
        .waiting: [
            [
                "........aa.........",
                "........aa.........",
                "...................",
                "........aa.........",
                "...................",
                "...ooooooooooooo...",
                "...ooooooooooooo...",
                "...ooeoooooooeoo...",
                "...ooeoooooooeoo...",
                ".ooooooooooooooo...",
                ".ooooooooooooooo...",
                "...ooooooooooooo...",
                "...ooooooooooooo...",
                "...o.o.......o.o...",
                "...o.o.......o.o...",
            ],
        ],
        .done: [
            [
                "...................",
                "...................",
                "...................",
                "...................",
                "...................",
                "...................",
                "...................",
                "..ooooooooooooooo..",
                "..oooeoooooooeooo..",
                "..ooeoeoooooeoeoo..",
                "ooooooooooooooooooo",
                "ooooooooooooooooooo",
                "..ooooooooooooooo..",
                "...o.o.......o.o...",
                "...o.o.......o.o...",
            ],
            [
                "...................",
                "...ooooooooooooo...",
                "...ooeoooooooeoo...",
                "...oeoeoooooeoeo...",
                "...ooooooooooooo...",
                ".ooooooooooooooooo.",
                ".ooooooooooooooooo.",
                "...ooooooooooooo...",
                "...ooooooooooooo...",
                "...o.o.......o.o...",
                "...o.o.......o.o...",
                "...................",
                "...................",
                "...................",
                "...................",
            ],
        ],
        .sleeping: [
            [
                "...................",
                "...................",
                "...................",
                "...................",
                "...............sss.",
                "................s..",
                "...............sss.",
                "...................",
                "...................",
                "...................",
                "....o.o....o.o.....",
                "..oooooooooooooo...",
                "..ooeeooooooeeoo...",
                ".oooooooooooooooo..",
                ".oooooooooooooooo..",
            ],
            [
                "...................",
                "...................",
                ".............ssss..",
                "...............s...",
                "..............s....",
                ".............ssss..",
                "...................",
                "...................",
                "...................",
                "....o.o....o.o.....",
                "....o.o....o.o.....",
                "..oooooooooooooo...",
                "..ooeeooooooeeoo...",
                ".oooooooooooooooo..",
                ".oooooooooooooooo..",
            ],
        ],
        .offline: [
            [
                "...................",
                "...................",
                "...................",
                "...................",
                "...................",
                "...................",
                "...................",
                "...................",
                "...................",
                "..oooooooooooooo...",
                "..ooeeooooooeeoo...",
                ".oooooooooooooooo..",
                ".oooooooooooooooo..",
                "...o.o......o.o....",
                "...o.o......o.o....",
            ],
        ],
        .limit: [
            [
                "..............r.r..",
                ".............r...r.",
                "...................",
                ".............r...r.",
                "..............r.r..",
                "...ooooooooooooo...",
                "...oeoooooooooeo...",
                "...ooeeoooooeeoo...",
                "...ooeoooooooeoo...",
                ".ooooooooooooooooo.",
                ".ooooooooooooooooo.",
                "...ooooooooooooo...",
                "...ooooooooooooo...",
                "...o.o.......o.o...",
                "...o.o.......o.o...",
            ],
            [
                "...................",
                "...............r.r.",
                "...................",
                "...............r.r.",
                "...................",
                "...ooooooooooooo...",
                "...oeoooooooooeo...",
                "...ooeeoooooeeoo...",
                "...ooeoooooooeoo...",
                ".ooooooooooooooooo.",
                ".ooooooooooooooooo.",
                "...ooooooooooooo...",
                "...ooooooooooooo...",
                "...o.o.......o.o...",
                "...o.o.......o.....",
            ],
        ],
    ]
}
