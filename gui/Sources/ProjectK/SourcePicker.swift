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
                .lineLimit(2, reservesSpace: true)
        }
    }

    /// What the typed source is, or why it is none.
    private var note: String {
        if let problem = workbench.sourceProblem {
            return problem
        }
        if workbench.source.value.isEmpty {
            switch workbench.sourceKind {
            case .version:
                return "A release from \(workbench.oldest) up: \(workbench.versions.joined(separator: ", "))"
            case .branch:
                return "A branch of \(workbench.repository), like master."
            case .commit:
                return "The id of a commit of \(workbench.repository)."
            }
        }
        guard let version = workbench.kivyVersion, !workbench.isResolving else { return "Looking it up…" }
        switch workbench.sourceKind {
        case .version:
            return "Release \(version). From \(workbench.oldest) up there are \(workbench.versions.joined(separator: ", "))."
        case .branch, .commit:
            return "It is Kivy \(version)."
        }
    }
}
