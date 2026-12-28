//
//  PlatformBuildView.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// What one platform is built with: the environment of its build, a
/// variable a line, like `USE_SDL2 = 1`, then what else cibuildwheel is
/// told for it.
@View
struct PlatformBuildView {
    let build: PlatformBuild

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(build.title)
                .font(Theme.heading)
                .foregroundStyle(.secondary)
                .padding(.top, 4)
            if build.environment.isEmpty && build.options.isEmpty {
                Text("Nothing is set: Kivy is built as it is.")
                    .font(Theme.detail)
                    .foregroundStyle(.secondary)
            } else {
                VStack(alignment: .leading, spacing: 0) {
                    ForEach(build.environment) { setting in
                        BuildSettingRow(setting: setting, isVariable: true)
                    }
                    ForEach(build.options) { setting in
                        BuildSettingRow(setting: setting, isVariable: false)
                    }
                }
                .padding(.vertical, 6)
                .frame(maxWidth: .infinity, alignment: .leading)
                .background(Theme.card)
                .cornerRadius(Theme.corner)
            }
        }
    }
}
