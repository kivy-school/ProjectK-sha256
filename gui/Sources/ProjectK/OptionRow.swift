//
//  OptionRow.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// One setting: its name, the variable it sets, the platforms it is for,
/// and a field for its value.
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
                Text(trouble.map { "\(platforms): \($0)" } ?? platforms)
                    .font(Theme.detail)
                    .foregroundStyle(trouble == nil ? AnyShapeStyle(.tertiary) : AnyShapeStyle(Theme.bad))
                    .lineLimit(1)
                    .fixedSize()
            }
            TextField(option.placeholder, text: text)
                .textFieldStyle(.roundedBorder)
                .font(Theme.mono)
        }
        .padding(.horizontal, Theme.rowPad)
        .padding(.vertical, 10)
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    /// What is wrong with it, while a platform it is for is to be built.
    private var trouble: String? {
        guard !option.problem.isEmpty, !workbench.chosenPlatforms.isDisjoint(with: option.platforms) else {
            return nil
        }
        return option.problem
    }

    /// The platforms it is for, by their names.
    private var platforms: String {
        let titles = workbench.platforms.filter { option.platforms.contains($0.name) }.map(\.title)
        return titles.isEmpty ? "all" : titles.joined(separator: ", ")
    }
}
