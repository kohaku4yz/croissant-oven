import ActivityKit
import SwiftUI
import WidgetKit

@main
struct ClawdIslandBundle: WidgetBundle {
    var body: some Widget {
        ClawdLiveActivity()
    }
}

struct ClawdLiveActivity: Widget {
    var body: some WidgetConfiguration {
        ActivityConfiguration(for: ClawdAttributes.self) { context in
            ClawdCard(state: context.state, side: 116)
                .padding(.horizontal, 14)
                .padding(.vertical, 12)
                .activityBackgroundTint(ClawdColor.card)
                .activitySystemActionForegroundColor(.white)
                .environment(\.maskSetup, context.state.setup)
        } dynamicIsland: { context in
            DynamicIsland {
                DynamicIslandExpandedRegion(.bottom) {
                    ClawdCard(state: context.state, side: 290.0 / 3)
                        .padding(.horizontal, 6)
                        .environment(\.maskSetup, context.state.setup)
                }
            } compactLeading: {
                ClawdSmall(status: context.state.status, unit: 5.0 / 3, moves: context.state.moves ?? true)
                    .padding(.leading, 2)
                    .environment(\.maskSetup, context.state.setup)
            } compactTrailing: {
                StatusDot(status: context.state.status).padding(.trailing, 4)
            } minimal: {
                ClawdSmall(status: context.state.status, unit: 4.0 / 3, moves: context.state.moves ?? true)
                    .environment(\.maskSetup, context.state.setup)
            }
            .keylineTint(ClawdColor.body)
        }
    }
}
