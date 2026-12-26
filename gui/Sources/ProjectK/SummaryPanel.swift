//
//  SummaryPanel.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// What the enabled patches come to: the files they change and what they
/// set for the build. Beside the patches, when it is asked for.
@View
struct SummaryPanel {
    let workbench: Workbench

    var body: some View {
        ScrollView {
            MergedPatchView(workbench: workbench)
                .padding(Theme.pad)
                .frame(maxWidth: .infinity, alignment: .leading)
        }
    }
}
