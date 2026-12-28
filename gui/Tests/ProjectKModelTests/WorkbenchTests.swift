import Foundation
import Testing
@testable import ProjectKModel

@MainActor
struct WorkbenchTests {
    let fake = FakeServer()

    private func loaded() async -> Workbench {
        await fake.answer("/api/state", stateJSON)
        let workbench = Workbench(server: fake.server, pollInterval: .zero, typingPause: .zero)
        await workbench.load()
        await workbench.settle()
        return workbench
    }

    /// Types a source and waits for the server to say what it is.
    private func type(_ text: String, as kind: SourceKind = .version, into workbench: Workbench) async {
        workbench.pick(kind: kind)
        workbench.type(text)
        await workbench.settle()
    }

    /// What the server was last asked to keep as the settings.
    private func keptSettings() async -> KeptSettings? {
        let body = await fake.bodies(of: "/api/settings").last ?? ""
        return try? JSONDecoder().decode(KeptSettings.self, from: Data(body.utf8))
    }

    @Test func loadingPicksTheNewestReleaseAndThisMachine() async {
        let workbench = await loaded()
        #expect(workbench.isLoaded)
        #expect(workbench.sourceKind == .version)
        #expect(workbench.sourceText == "3.0.0")
        #expect(workbench.kivyVersion == "3.0.0")
        #expect(workbench.kivyTitle == "Kivy 3.0.0")
        #expect(workbench.oldest == "2.3.1")
        #expect(workbench.chosenPlatforms == ["macos"])
        #expect(workbench.chosenPythons == ["cp313"])
        #expect(workbench.enabledPatches.isEmpty)
        #expect(workbench.patches.map(\.name) == [
            "kivy-vulkan/external-providers", "kivy-vulkan/window/no-sdl", "kivy-vulkan/window/metal-layer",
            "mobile-support",
        ])
        #expect(workbench.offeredPatches == ["kivy-vulkan/window/metal-layer", "mobile-support"])
        #expect(workbench.wheels == ["old.whl"])
        #expect(workbench.wheelhouseInProject == "./wheelhouse")
        #expect(workbench.problem == nil)
        #expect(workbench.blocker == nil)
    }

    @Test func aPatchThatIsNotForTheKivyCannotBeEnabled() async {
        let workbench = await loaded()
        workbench.setPatches("kivy-vulkan/external-providers", enabled: true)
        #expect(workbench.enabledPatches.isEmpty)
        await type("2.3.2", into: workbench)
        workbench.setPatches("mobile-support", enabled: true)
        workbench.setPatches("kivy-vulkan/external-providers", enabled: true)
        // In the order of the tree, not the order they were enabled in.
        #expect(workbench.orderedPatches == ["kivy-vulkan/external-providers", "mobile-support"])
        // Back on a Kivy it is not for, it is dropped.
        await type("3.0.0", into: workbench)
        #expect(workbench.orderedPatches == ["mobile-support"])
        #expect(workbench.mergedFiles.map(\.patches) == [["mobile-support"]])
    }

    @Test func aGroupEnablesItsPatchesForTheKivy() async throws {
        let workbench = await loaded()
        let vulkan = try #require(workbench.tree.first)
        let window = try #require(vulkan.children.last)
        await type("2.3.2", into: workbench)
        #expect(workbench.offeredCount(in: vulkan) == 2)
        #expect(!workbench.isEnabled(vulkan))

        workbench.setPatches("kivy-vulkan", enabled: true)
        #expect(workbench.orderedPatches == ["kivy-vulkan/external-providers", "kivy-vulkan/window/no-sdl"])
        #expect(workbench.isEnabled(vulkan))
        #expect(workbench.isEnabled(window))
        #expect(workbench.enabledCount(in: vulkan) == 2)

        // One of them off: the group is no longer wholly enabled.
        workbench.setPatches("kivy-vulkan/window/no-sdl", enabled: false)
        #expect(!workbench.isEnabled(vulkan))
        #expect(!workbench.isEnabled(window))
        #expect(workbench.enabledCount(in: vulkan) == 1)

        // A group inside of it, then all of it off.
        workbench.setPatches("kivy-vulkan/window", enabled: true)
        #expect(workbench.isEnabled(vulkan))
        workbench.setPatches("kivy-vulkan", enabled: false)
        #expect(workbench.enabledPatches.isEmpty)

        // On another Kivy the group is other patches.
        await type("3.0.0", into: workbench)
        #expect(workbench.isOffered(vulkan))
        workbench.setPatches("kivy-vulkan", enabled: true)
        #expect(workbench.orderedPatches == ["kivy-vulkan/window/metal-layer"])
        #expect(workbench.isEnabled(vulkan))
        await workbench.settle()
    }

    @Test func enablingAPatchAsksForTheMergedPatch() async {
        let workbench = await loaded()
        await type("2.3.2", into: workbench)
        workbench.setPatches("kivy-vulkan", enabled: true)
        await workbench.settle()
        #expect(workbench.mergedFiles == [
            MergedFile(path: "kivy/external-providers.py", patches: ["kivy-vulkan/external-providers"]),
            MergedFile(path: "kivy/no-sdl.py", patches: ["kivy-vulkan/window/no-sdl"]),
        ])
        #expect(workbench.platformBuilds == [
            PlatformBuild(name: "macos", title: "macos", environment: [BuildSetting(key: "USE_SDL2", value: "0")]),
        ])
        let asked = await fake.bodies(of: "/api/preview").last
        #expect(asked?.contains(#""source":{"kind":"version","value":"2.3.2"}"#) == true)
        #expect(asked?.contains(#""patches":["kivy-vulkan\/external-providers","kivy-vulkan\/window\/no-sdl"]"#) == true)
        #expect(asked?.contains(#""platforms":["macos"]"#) == true)
    }

    @Test func aFileAPatchAddsIsSaidToBeAdded() async {
        let workbench = await loaded()
        await type("2.3.2", into: workbench)
        workbench.setPatches("mobile-support", enabled: true)
        await workbench.settle()
        #expect(workbench.mergedFiles == [
            MergedFile(path: "kivy/mobile-support.py", patches: ["mobile-support"], change: .added),
        ])
        // A file that is patched says nothing beside it.
        #expect(FileChange.added.word == "added")
        #expect(FileChange.removed.word == "removed")
        #expect(FileChange.patched.word.isEmpty)
    }

    @Test func theEnabledPatchesAreExportedIntoTheProject() async {
        let workbench = await loaded()
        #expect(workbench.exportFolderInProject == "./kivy-patch")
        await type("2.3.2", into: workbench)
        // No patch is enabled: there is nothing to export.
        #expect(!workbench.canExport)
        #expect(await !workbench.exportPatch())
        #expect(await fake.bodies(of: "/api/export").isEmpty)

        workbench.setPatches("mobile-support", enabled: true)
        workbench.setPatches("kivy-vulkan/external-providers", enabled: true)
        await workbench.settle()
        #expect(workbench.canExport)
        #expect(!workbench.isExported)
        await fake.answer("/api/export", #"{"folder": "/work/app/kivy-patch", "version": "2.3.2", "files": 2}"#)
        #expect(await workbench.exportPatch())
        // In the order they are merged in, and nothing of the platforms.
        #expect(await fake.bodies(of: "/api/export") == [
            #"{"patches":["kivy-vulkan\/external-providers","mobile-support"],"#
                + #""source":{"kind":"version","value":"2.3.2"}}"#,
        ])
        #expect(workbench.isExported)
        #expect(!workbench.isExporting)
        #expect(workbench.exportFolderInProject == "./kivy-patch")

        // Another pick is not what was exported, until it is picked again.
        workbench.setPatches("mobile-support", enabled: false)
        await workbench.settle()
        #expect(!workbench.isExported)
        workbench.setPatches("mobile-support", enabled: true)
        await workbench.settle()
        #expect(workbench.isExported)
    }

    @Test func anExportTheServerRefusesIsShown() async {
        let workbench = await loaded()
        await type("2.3.2", into: workbench)
        workbench.setPatches("mobile-support", enabled: true)
        await workbench.settle()
        await fake.answer(
            "/api/export", status: 400,
            #"{"error": "./kivy-patch has files in it and is no export of this"}"#)
        #expect(await !workbench.exportPatch())
        #expect(workbench.problem == "./kivy-patch has files in it and is no export of this")
        #expect(!workbench.isExported)
        #expect(workbench.canExport)
    }

    @Test func whatTheChosenPlatformsAreBuiltWithIsAskedFor() async {
        let workbench = await loaded()
        await type("2.3.2", into: workbench)
        #expect(workbench.platformBuilds == [
            PlatformBuild(name: "macos", title: "macos", environment: [BuildSetting(key: "USE_SDL2", value: "1")]),
        ])
        workbench.setPlatform("ios", chosen: true)
        // The Kivy is the one it was: a build does not wait for the answer.
        #expect(workbench.blocker == nil)
        await workbench.settle()
        // In the order the server has the platforms.
        #expect(workbench.platformBuilds.map(\.name) == ["macos", "ios"])
        let asked = await fake.bodies(of: "/api/preview").count
        // Chosen already: nothing to ask.
        workbench.setPlatform("ios", chosen: true)
        await workbench.settle()
        #expect(await fake.bodies(of: "/api/preview").count == asked)
        workbench.setPlatform("macos", chosen: false)
        workbench.setPlatform("ios", chosen: false)
        await workbench.settle()
        #expect(workbench.platformBuilds.isEmpty)
    }

    @Test func aBranchOrACommitIsTheKivyTheServerSays() async {
        let workbench = await loaded()
        // The branch field starts with master, the commit field empty.
        workbench.pick(kind: .branch)
        #expect(workbench.sourceText == "master")
        await workbench.settle()
        #expect(workbench.kivyVersion == "3.0.0.dev0")
        #expect(workbench.kivyTitle == "Kivy master (3.0.0.dev0)")
        #expect(workbench.offeredPatches == ["mobile-support"])
        #expect(workbench.canBuild)

        workbench.pick(kind: .commit)
        await workbench.settle()
        #expect(workbench.sourceText.isEmpty)
        #expect(workbench.kivyVersion == nil)
        #expect(workbench.blocker == "Type the commit of Kivy to build.")
        await type(" 5cddda69d0 ", as: .commit, into: workbench)
        #expect(workbench.source == KivySource(kind: .commit, value: "5cddda69d0"))
        #expect(workbench.kivyTitle == "Kivy 5cddda69d0 (3.0.0.dev0)")

        // What was typed for a kind is there again when it is picked again.
        workbench.pick(kind: .version)
        #expect(workbench.sourceText == "3.0.0")
        await workbench.settle()
        #expect(workbench.kivyVersion == "3.0.0")
    }

    @Test func whatIsNoKivyIsSaidBesideTheField() async {
        let workbench = await loaded()
        workbench.setPatches("mobile-support", enabled: true)
        await type("2.9.9", into: workbench)
        #expect(workbench.sourceProblem == "PyPI has no Kivy 2.9.9")
        #expect(workbench.blocker == "PyPI has no Kivy 2.9.9")
        // Not a problem of the server: nothing to dismiss.
        #expect(workbench.problem == nil)
        #expect(workbench.kivyVersion == nil)
        #expect(workbench.offeredPatches.isEmpty)
        #expect(!workbench.canBuild)
        #expect(await workbench.startBuild() == false)
        // What was enabled is still enabled once there is a Kivy again.
        await type("2.3.2", into: workbench)
        #expect(workbench.sourceProblem == nil)
        #expect(workbench.orderedPatches == ["mobile-support"])
        #expect(workbench.canBuild)

        await type("nope", as: .branch, into: workbench)
        #expect(workbench.sourceProblem == "kivy/kivy has no branch nope")
        await type("", as: .branch, into: workbench)
        #expect(workbench.sourceProblem == nil)
        #expect(workbench.blocker == "Type the branch of Kivy to build.")
    }

    @Test func onlyWhatThisMachineBuildsCanBeChosen() async {
        let workbench = await loaded()
        workbench.setPlatform("windows", chosen: true)
        workbench.setPlatform("ios", chosen: true)
        #expect(workbench.chosenPlatforms == ["macos", "ios"])
        workbench.setPlatform("macos", chosen: false)
        workbench.setPlatform("ios", chosen: false)
        #expect(!workbench.canBuild)
        workbench.setPython("cp39", chosen: true)
        #expect(workbench.chosenPythons == ["cp313"])
    }

    @Test func aPlatformNeedsOneOfItsPythonsChosen() async {
        let workbench = await loaded()
        #expect(workbench.blocker == nil)
        #expect(workbench.isBuilt("cp312"))
        workbench.setPlatform("macos", chosen: false)
        #expect(workbench.blocker == "Choose a platform to build for.")
        #expect(!workbench.isBuilt("cp312"))
        // iOS has no cp312 wheels.
        workbench.setPlatform("ios", chosen: true)
        #expect(!workbench.isBuilt("cp312"))
        #expect(workbench.isBuilt("cp313"))
        workbench.setPython("cp313", chosen: false)
        #expect(workbench.blocker == "Choose a Python to build for.")
        workbench.setPython("cp312", chosen: true)
        #expect(workbench.blocker == "None of the chosen Pythons has iOS wheels.")
        #expect(!workbench.canBuild)
        workbench.setPython("cp314", chosen: true)
        #expect(workbench.canBuild)
    }

    @Test func aBuildIsFollowedToItsEnd() async {
        let workbench = await loaded()
        await type("2.3.2", into: workbench)
        workbench.setPatches("kivy-vulkan", enabled: true)
        await workbench.settle()
        await fake.answer("/api/builds", #"{"build": 1}"#)
        await fake.answer("/api/builds/1", """
            {"build": 1, "status": "running", "error": "", "wheels": [],
             "order": {"source": {"kind": "version", "value": "2.3.2"},
                       "patches": ["kivy-vulkan/external-providers", "kivy-vulkan/window/no-sdl"],
                       "platforms": ["macos"], "pythons": ["cp313"]},
             "lines": ["== Kivy 2.3.2", "source in /x"], "next": 2}
            """)
        await fake.answer("/api/builds/1", """
            {"build": 1, "status": "done", "error": "", "wheels": ["kivy.whl"],
             "lines": ["== cibuildwheel --platform macos", "$ cibuildwheel"], "next": 4}
            """)
        await fake.answer("/api/wheels", #"{"wheels": ["kivy.whl", "old.whl"]}"#)

        #expect(await workbench.startBuild())
        #expect(workbench.isBuilding)
        #expect(!workbench.canBuild)
        #expect(workbench.build?.order?.source.label == "Kivy 2.3.2")
        await workbench.settle()

        let build = workbench.build
        #expect(build?.status == .done)
        #expect(build?.wheels == ["kivy.whl"])
        #expect(build?.lines.map(\.id) == [0, 1, 2, 3])
        #expect(build?.step == "cibuildwheel --platform macos")
        #expect(build?.lines.last?.isCommand == true)
        #expect(workbench.wheels == ["kivy.whl", "old.whl"])
        #expect(workbench.canBuild)

        let order = await fake.bodies(of: "/api/builds").last ?? ""
        #expect(order.contains(#""source":{"kind":"version","value":"2.3.2"}"#))
        #expect(order.contains(#""platforms":["macos"]"#))
        #expect(order.contains(#""pythons":["cp313"]"#))
        #expect(order.contains(#""patches":["kivy-vulkan\/external-providers","kivy-vulkan\/window\/no-sdl"]"#))
        #expect(build?.order?.patches == ["kivy-vulkan/external-providers", "kivy-vulkan/window/no-sdl"])
        // Each time it asked for what came after what it had.
        let asked = await fake.requests.map(\.path).filter { $0.hasPrefix("/api/builds/1") }
        #expect(asked == ["/api/builds/1?after=0", "/api/builds/1?after=2"])
    }

    @Test func whatTheServerRefusesIsShown() async {
        let workbench = await loaded()
        await fake.answer("/api/builds", status: 400, #"{"error": "a build is running already"}"#)
        #expect(await workbench.startBuild() == false)
        #expect(workbench.problem == "a build is running already")
        #expect(workbench.build == nil)
        workbench.dismissProblem()
        #expect(workbench.problem == nil)
    }

    @Test func onlyTheLastLinesOfALongBuildAreKept() {
        var run = BuildRun(number: 1)
        let lines = (0..<1000).map { "line \($0)" }
        let progress = BuildProgress(
            build: 1, status: .running, error: "", order: nil, wheels: [], lines: lines, next: 1000
        )
        run.take(progress, limit: 600)
        #expect(run.lines.count == 600)
        #expect(run.lines.first?.id == 400)
        #expect(run.lineCount == 1000)
    }

    @Test func aPageLoadedAgainFindsItsBuild() async {
        await fake.answer("/api/state", stateJSON.replacing(#""build": null"#, with: #""build": 3"#))
        await fake.answer("/api/builds/3", """
            {"build": 3, "status": "failed", "error": "cibuildwheel ended with 1", "wheels": [],
             "order": {"source": {"kind": "branch", "value": "master"}, "patches": [],
                       "platforms": ["ios"], "pythons": ["cp313", "cp314"]},
             "lines": ["== cibuildwheel ended with 1"], "next": 1}
            """)
        await fake.answer("/api/wheels", #"{"wheels": []}"#)
        let workbench = Workbench(server: fake.server, pollInterval: .zero, typingPause: .zero)
        await workbench.load()
        await workbench.settle()
        #expect(workbench.build?.number == 3)
        #expect(workbench.build?.status == .failed)
        #expect(workbench.build?.error == "cibuildwheel ended with 1")
        // What it was asked to build, the server says.
        #expect(workbench.build?.order == BuildOrder(
            source: KivySource(kind: .branch, value: "master"), patches: [], platforms: ["ios"],
            pythons: ["cp313", "cp314"]
        ))
    }

    // MARK: - Settings

    @Test func theSettingsOfTheProjectAreLoaded() async {
        let workbench = await loaded()
        #expect(workbench.page == .patches)
        #expect(workbench.options.map(\.name) == ["ANDROID_HOME", "ANDROID_API_LEVEL", "USE_SDL2"])
        // A part of Kivy is switched, the others are typed.
        #expect(workbench.typedOptions.map(\.name) == ["ANDROID_HOME", "ANDROID_API_LEVEL"])
        #expect(workbench.switches.map(\.name) == ["USE_SDL2"])
        #expect(workbench.switchState("USE_SDL2") == .unset)
        #expect(workbench.platformTitles(of: workbench.options[0]) == "Android")
        #expect(workbench.platformTitles(of: workbench.options[2]) == "all")
        #expect(workbench.optionText("ANDROID_HOME") == "")
        #expect(workbench.variables.map(\.name) == ["USE_X"])
        #expect(workbench.variables.map(\.value) == ["1"])
        #expect(workbench.settingsProblem == nil)
    }

    @Test func aPlatformThatNeedsASettingStopsTheBuild() async {
        let workbench = await loaded()
        workbench.setPlatform("android", chosen: true)
        #expect(workbench.blocker == "Android needs the Android SDK: see Settings")
        #expect(workbench.options.first?.problem == "required")
        #expect(!workbench.canBuild)
        // Kept by the server, which then finds nothing in the way.
        await fake.answer("/api/settings", keptStateJSON(sdk: "/sdk", variables: [("USE_X", "1")]))
        workbench.setOption("ANDROID_HOME", to: " /sdk ")
        await workbench.settle()
        #expect(await fake.bodies(of: "/api/settings").count == 1)
        let kept = await keptSettings()
        #expect(kept == KeptSettings(
            values: ["ANDROID_HOME": "/sdk"], variables: [EnvironmentVariable(name: "USE_X", value: "1")]))
        #expect(workbench.optionText("ANDROID_HOME") == " /sdk ")
        #expect(workbench.options.first?.value == "/sdk")
        #expect(workbench.options.first?.problem == "")
        #expect(workbench.blocker == nil)
        #expect(workbench.canBuild)
    }

    @Test func aPartOfKivyIsKeptAtOnceAndTheBuildsAskedForAgain() async {
        let workbench = await loaded()
        await fake.answer("/api/settings", keptStateJSON(sdk: "", variables: [("USE_X", "1")], sdl2: "0"))
        let asked = await fake.bodies(of: "/api/preview").count
        workbench.setSwitch("USE_SDL2", to: .off)
        #expect(workbench.switchState("USE_SDL2") == .off)
        // Nothing of the Kivy to build has changed.
        #expect(workbench.blocker == nil)
        await workbench.settle()
        let kept = await keptSettings()
        #expect(kept?.values == ["USE_SDL2": "0"])
        #expect(workbench.switches.first?.value == "0")
        // What is set is a part of what the platforms are built with.
        #expect(await fake.bodies(of: "/api/preview").count == asked + 1)
        // Set to what it is already: nothing to keep.
        workbench.setSwitch("USE_SDL2", to: .off)
        await workbench.settle()
        #expect(await fake.bodies(of: "/api/settings").count == 1)
        // Left to the patches and to Kivy again, it is not set.
        workbench.setSwitch("USE_SDL2", to: .unset)
        await workbench.settle()
        let left = await keptSettings()
        #expect(left?.values == [:])
        // What is typed is no switch.
        workbench.setSwitch("ANDROID_HOME", to: .on)
        await workbench.settle()
        #expect(workbench.optionText("ANDROID_HOME") == "")
        #expect(await fake.bodies(of: "/api/settings").count == 2)
    }

    @Test func anOptionThatIsNoneOfTheSettingsIsNotKept() async {
        let workbench = await loaded()
        workbench.setOption("NO_SUCH_OPTION", to: "1")
        await workbench.settle()
        #expect(await fake.bodies(of: "/api/settings").isEmpty)
        #expect(workbench.optionText("NO_SUCH_OPTION") == "")
    }

    @Test func otherVariablesAreKeptOnceTheyHaveAName() async {
        let workbench = await loaded()
        await fake.answer("/api/settings", keptStateJSON(sdk: "", variables: [("USE_X", "1")]))
        workbench.addVariable()
        await workbench.settle()
        // A row without a name is no variable yet: nothing to keep.
        #expect(workbench.variables.count == 2)
        #expect(await fake.bodies(of: "/api/settings").isEmpty)
        let row = workbench.variables[1].id
        workbench.setVariable(row, value: "on")
        workbench.setVariable(row, name: " KIVY_NO_ARGS ")
        #expect(workbench.variable(row) == VariableRow(id: row, name: " KIVY_NO_ARGS ", value: "on"))
        await workbench.settle()
        let kept = await keptSettings()
        #expect(kept?.variables == [
            EnvironmentVariable(name: "USE_X", value: "1"), EnvironmentVariable(name: "KIVY_NO_ARGS", value: "on"),
        ])
        // Removed, it is not kept any more.
        workbench.removeVariable(workbench.variables[0].id)
        await workbench.settle()
        let left = await keptSettings()
        #expect(left?.variables == [EnvironmentVariable(name: "KIVY_NO_ARGS", value: "on")])
        #expect(workbench.variables.map(\.id) == [row])
    }

    @Test func aSettingTheServerRefusesStopsTheBuild() async {
        let workbench = await loaded()
        await fake.answer(
            "/api/settings", status: 400, #"{"error": "ANDROID_API_LEVEL is a number: twenty"}"#)
        workbench.setOption("ANDROID_API_LEVEL", to: "twenty")
        await workbench.settle()
        #expect(workbench.settingsProblem == "ANDROID_API_LEVEL is a number: twenty")
        #expect(workbench.blocker == "A setting was not kept: ANDROID_API_LEVEL is a number: twenty")
        #expect(workbench.problem == nil)
        #expect(!workbench.canBuild)
    }

    @Test func aBuildWaitsForWhatWasJustTyped() async {
        let workbench = await loaded()
        workbench.setPlatform("android", chosen: true)
        await fake.answer("/api/settings", keptStateJSON(sdk: "/sdk", variables: [("USE_X", "1")]))
        await fake.answer("/api/builds", #"{"build": 1}"#)
        await fake.answer("/api/builds/1", """
            {"build": 1, "status": "done", "error": "", "wheels": [], "order": null, "lines": [], "next": 0}
            """)
        await fake.answer("/api/wheels", #"{"wheels": []}"#)
        workbench.setOption("ANDROID_HOME", to: "/sdk")
        // Not waited for: the build itself has the setting kept first.
        #expect(await workbench.startBuild())
        await workbench.settle()
        let asked = await fake.requests.map(\.path).filter { $0 == "/api/settings" || $0 == "/api/builds" }
        #expect(asked == ["/api/settings", "/api/builds"])
    }
}
