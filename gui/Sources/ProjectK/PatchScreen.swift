//
//  PatchScreen.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// The first tab, and all of it: the tree of patches to enable for the
/// picked Kivy.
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
