import ActivityKit
import SwiftUI

struct ClawdAttributes: ActivityAttributes {
    struct ContentState: Codable, Hashable {
        var status: ClawdStatus
        /// Used share of the 5-hour and 7-day limits in percent; nil hides the bar.
        var fiveHour: Int?
        var sevenDay: Int?
        /// Optional, so an island started by an older version can still be read.
        var action: ClawdAction?
        var hat: Bool?
        var moves: Bool?
        /// Debug / CI only: the mask the island draws and the timer origin. nil in every release.
        var setup: MaskSetup?
    }
}

extension ClawdCard {
    init(state: ClawdAttributes.ContentState, side: CGFloat) {
        self.init(status: state.status, action: state.action ?? state.status.actions[0], hat: state.hat ?? true,
                  fiveHour: state.fiveHour, sevenDay: state.sevenDay, side: side, moves: state.moves ?? true)
    }
}
