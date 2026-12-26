//
//  ProjectKApp.swift
//  ProjectK
//
//  The GUI of the `projectk` command: pick a release of Kivy, enable the
//  patches for it in the tree of patches, and have the server merge them
//  into one patch, apply it and build the wheels into the project's
//  wheelhouse. It runs in the page the command serves, and asks that server
//  for everything.
//

import NucleantUI

@main
struct ProjectKApp: NucleantApp {
    var body: some Scene {
        WindowGroup("ProjectK") {
            RootView()
        }
        .defaultSize(width: 1180, height: 760)
    }
}
