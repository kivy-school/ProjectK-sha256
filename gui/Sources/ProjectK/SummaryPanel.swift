//
//  SummaryPanel.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// What the picks come to: the files the enabled patches change, and what
/// each chosen platform is built with. Beside the patches, when it is asked
/// for.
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
