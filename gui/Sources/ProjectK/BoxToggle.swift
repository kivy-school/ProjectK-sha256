//
//  BoxToggle.swift
//  ProjectK
//

import NucleantUI

/// `BoxToggleStyle`'s body.
@View
struct BoxToggle {
    let configuration: ToggleStyleConfiguration

    @Environment(\.isEnabled) private var isEnabled

    var body: some View {
        let isOn = configuration.isOn
        let isEnabled = self.isEnabled
        HStack(spacing: 6) {
            CheckBox(isOn: isOn)
            configuration.label
        }
        .opacity(isEnabled ? 1 : 0.4)
        .contentShape(Rectangle())
        .onTapGesture {
            if isEnabled {
                configuration.isOn = !isOn
            }
        }
    }
}
