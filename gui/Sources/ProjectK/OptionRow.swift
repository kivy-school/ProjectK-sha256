//
//  OptionRow.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// One setting: what it is, the variable it sets, a field for its value,
/// and what a build takes while the field is empty.
@View
struct OptionRow {
    let workbench: Workbench
    let option: SettingOption

    var body: some View {
        let workbench = self.workbench
        let name = option.name
        let text = Binding(get: { workbench.optionText(name) }, set: { workbench.setOption(name, to: $0) })
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 8) {
                Text(option.title)
                    .fixedSize()
                Text(option.name)
                    .font(Theme.mono)
                    .foregroundStyle(.tertiary)
                    .lineLimit(1)
                Spacer(minLength: 8)
                Text(platforms)
                    .font(Theme.detail)
                    .foregroundStyle(.tertiary)
                    .lineLimit(1)
                    .fixedSize()
            }
            Text(option.description)
                .font(Theme.detail)
                .foregroundStyle(.secondary)
                .frame(maxWidth: .infinity, alignment: .leading)
            TextField(prompt, text: text)
                .textFieldStyle(.roundedBorder)
                .font(Theme.mono)
            Text(note)
                .font(Theme.detail)
                .foregroundStyle(isMissing ? AnyShapeStyle(Theme.bad) : AnyShapeStyle(.secondary))
                .frame(maxWidth: .infinity, alignment: .leading)
        }
        .padding(.horizontal, Theme.rowPad)
        .padding(.vertical, 12)
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    /// What the empty field shows: what a build takes without it, when
    /// that is a value.
    private var prompt: String {
        if !option.found.isEmpty {
            return option.found
        }
        return option.kind == "folder" ? "folder" : "value"
    }

    private var isSet: Bool {
        !workbench.optionText(option.name).trimmingCharacters(in: .whitespaces).isEmpty
    }

    /// What a platform it is for cannot be built without, while it is
    /// neither set nor found.
    private var missing: String? {
        guard !isSet, option.found.isEmpty, option.fallback.isEmpty else { return nil }
        return workbench.platforms.first { option.platforms.contains($0.name) && !$0.problem.isEmpty }?.problem
    }

    private var isMissing: Bool {
        missing != nil
    }

    /// The platforms it is for, by their names.
    private var platforms: String {
        let titles = workbench.platforms.filter { option.platforms.contains($0.name) }.map(\.title)
        return titles.isEmpty ? "every platform" : titles.joined(separator: ", ")
    }

    /// What a build takes for it.
    private var note: String {
        if isSet {
            return option.found.isEmpty ? "Set here." : "Set here, in place of \(option.found)."
        }
        if !option.found.isEmpty {
            return "Not set here: a build takes \(option.found), which this machine has."
        }
        if let missing {
            return missing
        }
        return option.fallback.isEmpty ? "Not set." : "Not set: \(option.fallback)."
    }
}
