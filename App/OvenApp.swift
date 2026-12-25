import SwiftUI

@main
struct OvenApp: App {
    var body: some Scene {
        WindowGroup {
            #if CLAWD_VARIANTS
            // `-clawdProbe YES` shows the shaping probe of the CI check (Shared/ClawdMotion.swift); variants build only.
            if UserDefaults.standard.bool(forKey: "clawdProbe") { BlinkProbe() } else { RootView() }
            #else
            RootView()
            #endif
        }
    }
}

struct RootView: View {
    @StateObject private var island = IslandController()
    @Environment(\.scenePhase) private var scenePhase

    var body: some View {
        NavigationStack { ControlView(island: island) }
            .tint(.white)
            .preferredColorScheme(.dark)
            .onAppear {
                island.becameActive()  // onChange below stays silent when the scene is active from the start
                readLaunchArguments()
            }
            .onChange(of: scenePhase) { phase in
                if phase == .active { island.becameActive() }
            }
    }

    /// For the recording on the CI simulator: `-show waiting` puts that status on the island, `-still YES` stops the motion.
    private func readLaunchArguments() {
        let launch = UserDefaults.standard
        if launch.string(forKey: "still") != nil { island.moves = !launch.bool(forKey: "still") }
        #if CLAWD_VARIANTS
        island.setup = MotionDebug.setup
        #endif
        guard let status = launch.string(forKey: "show").flatMap(ClawdStatus.init(rawValue:)) else { return }
        #if CLAWD_VARIANTS
        // A fresh island for every recording: end the one an earlier launch left (the start waits for it).
        if launch.bool(forKey: "clawdFresh") { island.hide() }
        #endif
        island.choose(status)
        #if CLAWD_VARIANTS
        let alerts = launch.double(forKey: "clawdAlertEvery")
        if alerts > 0 { island.alertEvery(alerts) }
        #endif
    }
}

/// The island's own page: pick a status by hand, hat, motion, sample usage.
struct ControlView: View {
    @ObservedObject var island: IslandController
    private let columns = Array(repeating: GridItem(.flexible(), spacing: 12), count: 3)

    var body: some View {
        ScrollView {
            VStack(spacing: 22) {
                ClawdCard(state: island.state, side: 116)
                    .padding(14)
                    .background(ClawdColor.card, in: RoundedRectangle(cornerRadius: 24))

                LazyVGrid(columns: columns, spacing: 12) {
                    ForEach(ClawdStatus.allCases) { status in
                        Button { island.choose(status) } label: {
                            VStack(spacing: 6) {
                                ClawdSmall(status: status, unit: 3, moves: island.moves)
                                Text(status.label).font(.system(size: 15, weight: .medium)).foregroundColor(.white)
                            }
                            .frame(maxWidth: .infinity)
                            .padding(.vertical, 12)
                            .background(ClawdColor.card, in: RoundedRectangle(cornerRadius: 16))
                            .overlay(RoundedRectangle(cornerRadius: 16)
                                .stroke(ClawdColor.body, lineWidth: island.isUp && island.status == status ? 2 : 0))
                        }
                    }
                }

                Toggle("戴圣诞帽", isOn: $island.wearsHat)
                    .tint(ClawdColor.body)
                    .onChange(of: island.wearsHat) { _ in island.refresh() }

                Toggle("会动（关掉省电）", isOn: $island.moves)
                    .tint(ClawdColor.body)
                    .onChange(of: island.moves) { _ in island.refresh() }

                Toggle("显示额度（示例数字）", isOn: $island.showsSampleUsage)
                    .tint(ClawdColor.body)
                    .onChange(of: island.showsSampleUsage) { _ in island.refresh() }

                Button(island.isTouring ? "巡演中，回桌面看小岛" : "七个状态轮一遍") { island.startTour() }
                    .buttonStyle(.borderedProminent)
                    .tint(ClawdColor.body)
                    .disabled(island.isTouring)

                if island.isUp {
                    Button("收起小岛", role: .destructive) { island.hide() }
                }
                if let problem = island.problem {
                    Text(problem).font(.footnote).foregroundColor(ClawdColor.amber)
                }
                Text("点一个状态，再回到桌面看小岛。长按小岛可以展开。「干活」多点几次会换动作。")
                    .font(.footnote).foregroundColor(.white.opacity(0.55))
            }
            .padding(20)
        }
        .foregroundColor(.white)
        .background(Color.black.ignoresSafeArea())
        .navigationTitle("小岛")
        .navigationBarTitleDisplayMode(.inline)
    }
}
