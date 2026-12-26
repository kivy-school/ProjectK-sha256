//
//  PatchNodeView.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// One folder of the tree of patches: a group, with what is under it, or a
/// patch.
@View
struct PatchNodeView {
    let workbench: Workbench
    let node: PatchNode

    var body: some View {
        if node.isGroup {
            PatchGroupView(workbench: workbench, group: node)
        } else {
            PatchRow(workbench: workbench, patch: node)
        }
    }
}
