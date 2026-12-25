import ActivityKit
import UIKit

@MainActor
final class IslandController: ObservableObject {
    @Published private(set) var status: ClawdStatus = .idle
    @Published private(set) var action: ClawdAction = .butterfly
    @Published private(set) var isUp = false
    @Published private(set) var isTouring = false
    @Published private(set) var problem: String?
    @Published var showsSampleUsage = true
    @Published var wearsHat = true
    @Published var moves = true
    #if CLAWD_VARIANTS
    /// Debug / CI only (launch arguments `-clawdMask`, `-clawdOriginEpoch`): handed to the island in the content state.
    var setup: MaskSetup?
    private var alertBackground = UIBackgroundTaskIdentifier.invalid
    #endif

    private var activity: Activity<ClawdAttributes>?
    private var tour: Task<Void, Never>?
    private var background = UIBackgroundTaskIdentifier.invalid
    /// True from the start of a tour to its end. iOS can stop the tour or the whole app in between, and then the island
    /// still shows a sample status; so this is kept outside the app's memory.
    private var tourUnfinished: Bool {
        get { UserDefaults.standard.bool(forKey: "tourUnfinished") }
        set { UserDefaults.standard.set(newValue, forKey: "tourUnfinished") }
    }

    init() {
        // An island from an earlier launch keeps running; take it over instead of adding a second one.
        if let running = Activity<ClawdAttributes>.activities.first(where: { $0.activityState == .active }) {
            activity = running
            status = running.content.state.status
            action = running.content.state.action ?? status.actions[0]
            showsSampleUsage = running.content.state.fiveHour != nil
            wearsHat = running.content.state.hat ?? true
            moves = running.content.state.moves ?? true
            isUp = true
        }
    }

    var state: ClawdAttributes.ContentState {
        #if CLAWD_VARIANTS
        let setup = self.setup
        #else
        let setup: MaskSetup? = nil
        #endif
        return .init(status: status, fiveHour: showsSampleUsage ? (status == .limit ? 96 : 42) : nil,
                     sevenDay: showsSampleUsage ? 18 : nil, action: action, hat: wearsHat, moves: moves,
                     setup: setup)
    }

    func choose(_ next: ClawdStatus) {
        tourUnfinished = false  // a status chosen by hand wins over the reset
        stopTour()
        Task { await show(next) }
    }

    func refresh() {
        guard isUp else { return }
        Task { await push() }
    }

    func hide() {
        tourUnfinished = false
        stopTour()
        // Let go first: a status chosen while the old island is still ending then starts a new one that we keep.
        let ending = Activity<ClawdAttributes>.activities
        activity = nil
        isUp = false
        Task {
            for running in ending { await running.end(nil, dismissalPolicy: .immediate) }
        }
    }

    /// One status every 3.5 s. iOS gives an app about 30 s after it leaves the screen, enough for all seven.
    func startTour() {
        stopTour()
        tourUnfinished = true
        isTouring = true
        background = UIApplication.shared.beginBackgroundTask { [weak self] in
            // The system wants the task ended before this handler returns; it is called on the main thread.
            MainActor.assumeIsolated {
                self?.stopTour()
            }
        }
        tour = Task {
            for next in ClawdStatus.allCases {
                await show(next)
                try? await Task.sleep(nanoseconds: 3_500_000_000)
                if Task.isCancelled { return }
            }
            await show(.idle)
            if !Task.isCancelled {
                tourUnfinished = false
                stopTour()
            }
        }
    }

    /// The app is on screen again. A tour that iOS cut short left its last sample status on the island; put it back to
    /// idle now, in the foreground, with no new background time.
    func becameActive() {
        guard tourUnfinished, !isTouring else { return }
        tourUnfinished = false
        guard isUp else { return }
        Task { await show(.idle) }
    }

    private func stopTour() {
        tour?.cancel()
        tour = nil
        isTouring = false
        if background != .invalid {
            UIApplication.shared.endBackgroundTask(background)
            background = .invalid
        }
    }

    private func show(_ next: ClawdStatus) async {
        // Tapping the same status again moves on to another of its animations.
        let others = next.actions.filter { $0 != action }
        action = others.randomElement() ?? next.actions[0]
        status = next
        await push()
    }

    #if CLAWD_VARIANTS
    /// CI only (`-clawdAlertEvery <seconds>`): an update with an alert makes the system open the island wide for a
    /// moment, so that the recording can see the expanded island. Runs in a background task of about 30 s.
    func alertEvery(_ seconds: Double) {
        endAlertBackground()
        alertBackground = UIApplication.shared.beginBackgroundTask { [weak self] in
            MainActor.assumeIsolated { self?.endAlertBackground() }
        }
        Task {
            for _ in 0..<5 {
                try? await Task.sleep(nanoseconds: UInt64(seconds * 1_000_000_000))
                await push(alert: true)
            }
            endAlertBackground()
        }
    }

    private func endAlertBackground() {
        guard alertBackground != .invalid else { return }
        UIApplication.shared.endBackgroundTask(alertBackground)
        alertBackground = .invalid
    }
    #endif

    private func push(alert: Bool = false) async {
        let content = ActivityContent(state: state, staleDate: nil)
        if let activity, activity.activityState == .active {
            #if CLAWD_VARIANTS
            if alert {
                await activity.update(content, alertConfiguration: AlertConfiguration(
                    title: "Clawd", body: "Oven", sound: .default))
                return
            }
            #endif
            await activity.update(content)
            return
        }
        guard ActivityAuthorizationInfo().areActivitiesEnabled else {
            isUp = false
            problem = "实时活动没有打开：设置 → Croissant Oven → 实时活动"
            return
        }
        do {
            activity = try Activity.request(attributes: ClawdAttributes(), content: content, pushType: nil)
            isUp = true
            problem = nil
        } catch {
            isUp = false
            problem = "小岛没有升起来：\(error.localizedDescription)"
        }
    }
}
