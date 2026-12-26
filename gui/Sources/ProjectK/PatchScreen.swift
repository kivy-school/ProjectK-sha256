//
//  PatchScreen.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// The first screen, and all of it: the tree of patches to enable for the
/// picked release.
@View
struct PatchScreen {
    let workbench: Workbench

    var body: some View {
        ScrollView {
            PatchTree(workbench: workbench)
                .padding(Theme.pad)
                .frame(maxWidth: .infinity, alignment: .leading)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}
