//
//  SourcePicker.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// The Kivy to build: what it is named by, a version, a branch or a commit,
/// and a field to type that in.
@View
struct SourcePicker {
    let workbench: Workbench

    var body: some View {
        let workbench = self.workbench
        let kind = Binding(get: { workbench.sourceKind }, set: { workbench.pick(kind: $0) })
        let text = Binding(get: { workbench.sourceText }, set: { workbench.type($0) })
        VStack(alignment: .leading, spacing: Theme.gap) {
            SectionTitle(title: "Kivy", detail: workbench.sourceKind == .version ? "PyPI" : workbench.repository)
            Picker(selection: kind) {
                ForEach(SourceKind.allCases, id: \.self) { kind in
                    Text(kind.title)
                        .fixedSize()
                        .tag(kind)
                }
            }
            .pickerStyle(.segmented)
            TextField(workbench.sourceKind.prompt, text: text)
                .textFieldStyle(.roundedBorder)
                .font(Theme.mono)
            Text(note)
                .font(Theme.detail)
                .foregroundStyle(workbench.sourceProblem == nil ? AnyShapeStyle(.secondary) : AnyShapeStyle(Theme.bad))
                .frame(maxWidth: .infinity, alignment: .leading)
                .lineLimit(2)
        }
    }

    /// Why the typed source is none, or the Kivy a branch or a commit is.
    /// A release says that itself.
    private var note: String {
        if let problem = workbench.sourceProblem {
            return problem
        }
        guard !workbench.source.value.isEmpty else { return "" }
        guard let version = workbench.kivyVersion, !workbench.isResolving else { return "…" }
        return workbench.sourceKind == .version ? "" : "Kivy \(version)"
    }
}
