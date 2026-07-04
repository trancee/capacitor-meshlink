import XCTest
@testable import MeshLinkPlugin

class MeshLinkTests: XCTestCase {
    func testPluginRegistersExpectedBridgeContract() {
        // Verifies the Capacitor bridge metadata stays in sync with `src/definitions.ts`
        // without requiring the native MeshLink framework to be linked.
        let plugin = MeshLinkPlugin()

        XCTAssertEqual(plugin.jsName, "MeshLink")

        let methodNames = Set(plugin.pluginMethods.map { $0.name })
        let expectedMethodNames: Set<String> = [
            "create", "start", "pause", "resume", "stop",
            "send", "forgetPeer", "updateBattery",
            "checkPermissions", "requestPermissions",
        ]
        XCTAssertEqual(methodNames, expectedMethodNames)
    }
}
