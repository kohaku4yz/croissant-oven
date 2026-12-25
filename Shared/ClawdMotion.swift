import CoreText
import SwiftUI
import UIKit

/// Which mask code runs. A release build has exactly one: `noclip`, with `ClawdBlinkA`. The other masks, the other fonts and
/// everything that switches between them exist only in the build that CI records (compilation condition `CLAWD_VARIANTS`,
/// see the simulator job of .github/workflows/build-ipa.yml); there the island's own process, which never sees launch
/// arguments, gets the mask and the timer origin inside the Live Activity's content state (`MaskSetup`).
///
/// - noclip (shipped): font A (no ligatures, every digit one em wide), an explicit frame wider than any timer string,
///   trailing edge, then a frame of one square, cut by a mask square. No `fixedSize`: the widget draws no timer text with it.
/// Variants build only:
/// - legacy: the mask as on `main` (text in a frame of one square). Loses Clawd on the island at the rollover: the control.
/// - wide: natural size, leading edge, a font whose "on" glyph has ink 25 em wide.
/// - a: font A, natural size via `fixedSize`, trailing edge, clipped (empty on the island).
/// - b: like wide, but the on / off glyph comes from a contextual rule for the last digit.
/// - nofix: like noclip, cut by `.clipped()` instead of a mask square.
/// - fixonly, clip, fixclip: the legacy font with `fixedSize` only, `.clipped()` only, or both.
enum MaskMode: String {
    case noclip
    #if CLAWD_VARIANTS
    case legacy, wide, a, b, nofix, fixonly, clip, fixclip
    #endif
    static let standard = MaskMode.noclip

    var fontFile: String {
        #if CLAWD_VARIANTS
        switch self {
        case .legacy, .fixonly, .clip, .fixclip: return "ClawdBlinkLegacy"
        case .wide: return "ClawdBlink"
        case .a, .nofix, .noclip: return "ClawdBlinkA"
        case .b: return "ClawdBlinkB"
        }
        #else
        return "ClawdBlinkA"
        #endif
    }
}

/// Debug / CI only (variants build): which mask the island draws and when its timers start, carried in the content state
/// because launch arguments never reach the widget process. A release sends nothing (nil) and ignores it.
struct MaskSetup: Codable, Hashable {
    /// A `MaskMode` raw value; text, so that a state with a mask this build does not know still decodes.
    var mask: String?
    /// Seconds since 1970 (even): every timer counts from this moment (plus its own start), so that CI can reach
    /// "10:00" at a known time.
    var origin: Double?
}

private struct MaskSetupKey: EnvironmentKey { static let defaultValue: MaskSetup? = nil }
extension EnvironmentValues {
    var maskSetup: MaskSetup? {
        get { self[MaskSetupKey.self] }
        set { self[MaskSetupKey.self] = newValue }
    }
}

#if CLAWD_VARIANTS
/// Launch arguments for CI and debugging only, read in the app process (variants build only).
enum MotionDebug {
    static let mask: MaskMode = UserDefaults.standard.string(forKey: "clawdMask").flatMap(MaskMode.init(rawValue:)) ?? .standard
    /// `-clawdOriginEpoch <epoch seconds>`.
    static let originEpoch: Date? = {
        let epoch = UserDefaults.standard.double(forKey: "clawdOriginEpoch")
        return epoch > 0 ? evenSecond(epoch) : nil
    }()
    /// `-clawdProbeLate <epoch seconds>`: when the probe page creates its second view.
    static let probeLate = UserDefaults.standard.double(forKey: "clawdProbeLate")

    /// The setup the island gets from the launch arguments, nil when there are none.
    static var setup: MaskSetup? {
        let mode = UserDefaults.standard.string(forKey: "clawdMask").flatMap(MaskMode.init(rawValue:))
        let origin = originEpoch?.timeIntervalSince1970
        return mode == nil && origin == nil ? nil : MaskSetup(mask: mode?.rawValue, origin: origin)
    }

    /// Even, so that every mask stays in step.
    static func evenSecond(_ epoch: Double) -> Date { Date(timeIntervalSince1970: (epoch / 2).rounded(.down) * 2) }
}
#endif

/// The switch font: a running timer set in it is a solid square on even seconds and empty on odd ones.
enum BlinkFont {
    static func name(_ mode: MaskMode) -> String { "\(mode.fontFile)-Regular" }

    /// Registered by hand as well as through UIAppFonts, because the process that draws Live Activities does not
    /// always load UIAppFonts.
    static func isReady(_ mode: MaskMode) -> Bool {
        if UIFont(name: name(mode), size: 10) != nil { return true }
        guard let url = Bundle.main.url(forResource: mode.fontFile, withExtension: "ttf") else { return false }
        CTFontManagerRegisterFontsForURL(url as CFURL, .process, nil)
        return UIFont(name: name(mode), size: 10) != nil
    }
}

/// A square that is there for one second and gone for the next, driven by the system's timer text.
///
/// The timer string grows over time ("9:59", "10:00", "59:59", "1:00:00", ...). Laid out in a frame of one square, a
/// longer string did not fit any more and the system cut it to "..." (set in a fallback font), so the picture showed
/// only through three dots. The fixed masks give the text its natural size and cut only the result to the square.
private struct Blink: View {
    let mode: MaskMode
    let origin: Date
    let start: Double
    let side: CGFloat
    /// Wider than any timer string ("10:00:00" is eight characters of one em each).
    private var wide: CGFloat { side * 12 }

    var body: some View { content }

    /// The shipped mask.
    private var noclip: some View {
        timer(.trailing)
            .frame(width: wide, height: side, alignment: .trailing)
            .frame(width: side, height: side, alignment: .trailing)
            .mask(Rectangle().frame(width: side, height: side))
    }

    #if CLAWD_VARIANTS
    @ViewBuilder private var content: some View {
        switch mode {
        case .noclip:
            noclip
        case .legacy:
            timer(.leading)
                .frame(width: side, height: side, alignment: .leading)
        case .fixonly:
            timer(.leading)
                .fixedSize(horizontal: true, vertical: false)
                .frame(width: side, height: side, alignment: .leading)
        case .clip:
            timer(.leading)
                .frame(width: side, height: side, alignment: .leading)
                .clipped()
        case .wide, .b, .fixclip:
            timer(.leading)
                .fixedSize(horizontal: true, vertical: false)
                .frame(width: side, height: side, alignment: .leading)
                .clipped()
        case .a:
            timer(.trailing)
                .fixedSize(horizontal: true, vertical: false)
                .frame(width: side, height: side, alignment: .trailing)
                .clipped()
        case .nofix:
            timer(.trailing)
                .frame(width: wide, height: side, alignment: .trailing)
                .frame(width: side, height: side, alignment: .trailing)
                .clipped()
        }
    }
    #else
    private var content: some View { noclip }
    #endif

    private func timer(_ alignment: TextAlignment) -> some View {
        Text(origin.addingTimeInterval(start), style: .timer)
            .font(.custom(BlinkFont.name(mode), fixedSize: side))
            .lineLimit(1)
            .multilineTextAlignment(alignment)
            .environment(\.locale, Locale(identifier: "en_US_POSIX"))  // the font only knows the digits 0 to 9
    }
}

#if CLAWD_VARIANTS
/// CI only (`-clawdProbe YES`): the same mask on a white square, once in a view drawn at launch and once in a view
/// created later (`-clawdProbeLate`). Both count from the same moment, so at any second they must be both on or both off.
/// If the left one differs after a live rollover, a timer that was updated live is shaped differently from a fresh one.
struct BlinkProbe: View {
    @State private var late = false
    private let side: CGFloat = 120

    var body: some View {
        let _ = BlinkFont.isReady(MotionDebug.mask)  // registers the font file of the chosen mask
        let origin = MotionDebug.originEpoch ?? Date(timeIntervalSinceReferenceDate: 0)
        VStack(spacing: 20) {
            Text("probe \(MotionDebug.mask.rawValue)").font(.footnote).foregroundColor(.gray)
            HStack(spacing: 24) {
                square(origin)
                if late { square(origin) } else { Color.clear.frame(width: side, height: side) }
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Color.black.ignoresSafeArea())
        .task {
            let wait = MotionDebug.probeLate - Date().timeIntervalSince1970
            if wait > 0 { try? await Task.sleep(nanoseconds: UInt64(wait * 1_000_000_000)) }
            late = true
        }
    }

    private func square(_ origin: Date) -> some View {
        Rectangle().fill(Color.white).frame(width: side, height: side)
            .mask(Blink(mode: MotionDebug.mask, origin: origin, start: 0, side: side))
    }
}
#endif

/// Shows its content only from `start` for `length` seconds (at most one) of every two-second loop: the overlap of
/// two blinking squares, one that has just come on and one that is about to go off.
private struct Window: ViewModifier {
    /// Neighbouring frames share a moment, so no gap flashes between them.
    static let overlap = 0.05
    let mode: MaskMode
    let origin: Date
    let start: Double
    let length: Double
    let side: CGFloat

    func body(content: Content) -> some View {
        content
            .frame(width: side, height: side)
            .mask(Blink(mode: mode, origin: origin, start: start, side: side))
            .mask(Blink(mode: mode, origin: origin, start: start + min(length + Self.overlap, 1) - 1, side: side))
    }
}

/// Stacks the frames of a loop, or shows one still frame when motion is off or cannot work.
private struct Loop<Frame: View>: View {
    let windows: [(start: Double, length: Double)]
    let side: CGFloat
    let still: Int
    let moves: Bool
    @ViewBuilder let frame: (Int) -> Frame
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.isLuminanceReduced) private var isLuminanceReduced
    @Environment(\.maskSetup) private var setup

    private var loopOrigin: Date {
        let now = Date(timeIntervalSinceReferenceDate: (Date().timeIntervalSinceReferenceDate / 2).rounded(.down) * 2 - 60)
        #if CLAWD_VARIANTS
        return setup?.origin.map(MotionDebug.evenSecond) ?? MotionDebug.originEpoch ?? now
        #else
        return now
        #endif
    }

    var body: some View {
        #if CLAWD_VARIANTS
        let mode = setup?.mask.flatMap(MaskMode.init(rawValue:)) ?? MotionDebug.mask
        #else
        let mode = MaskMode.standard
        #endif
        if !moves || reduceMotion || isLuminanceReduced || windows.count < 2 || !BlinkFont.isReady(mode) {
            frame(still).frame(width: side, height: side)
        } else {
            // Whole even seconds, so an update carries on in step with what was already on screen.
            let origin = loopOrigin
            ZStack {
                ForEach(windows.indices, id: \.self) { index in
                    frame(index)
                        .modifier(Window(mode: mode, origin: origin, start: windows[index].start,
                                         length: windows[index].length, side: side))
                }
            }
            .frame(width: side, height: side)
        }
    }
}

/// The big Clawd: eight pictures, a quarter of a second each.
struct ClawdActor: View {
    let action: ClawdAction
    let hat: Bool
    let side: CGFloat
    var moves = true

    var body: some View {
        Loop(windows: (0..<8).map { (Double($0) / 4, 0.25) }, side: side, still: 0, moves: moves) { index in
            Image("\(hat ? "santa-" : "")\(action.rawValue)-\(index)").resizable().frame(width: side, height: side)
        }
        .accessibilityElement()
        .accessibilityLabel("Clawd")
    }
}

/// The small Clawd for the closed island.
struct ClawdSmall: View {
    let status: ClawdStatus
    let unit: CGFloat
    var moves = true

    var body: some View {
        let beats = ClawdArt.beats(status)
        let width = unit * CGFloat(ClawdArt.columns), height = unit * CGFloat(ClawdArt.rows)
        Loop(windows: beats.map { ($0.start, $0.length) }, side: width, still: 0, moves: moves) { index in
            ClawdFigure(status: status, unit: unit, pose: beats.isEmpty ? 0 : beats[index].pose, beat: index)
        }
        .frame(width: width, height: height)
        .offset(y: -unit * lift)
        .accessibilityElement()
        .accessibilityLabel("Clawd，\(status.label)")
    }

    /// Some poses sit low on the canvas; lift them, in pixels, away from the island's round corner. The system clips
    /// at the canvas edge, so only poses with that much empty space on top can be lifted.
    private var lift: CGFloat {
        switch status {
        case .idle: return 2.5
        case .offline: return 4
        case .sleeping: return 1.5
        default: return 0
        }
    }
}
