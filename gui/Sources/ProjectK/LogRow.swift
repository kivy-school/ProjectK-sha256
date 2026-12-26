//
//  LogRow.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

@View
struct LogRow {
    let line: LogLine

    var body: some View {
        Text(line.text.isEmpty ? " " : line.text)
            .font(Theme.mono)
            .foregroundStyle(color)
            .lineLimit(4)
            .frame(maxWidth: .infinity, alignment: .leading)
    }

    private var color: Color {
        if line.isStep {
            Theme.logStep
        } else if line.isCommand {
            Theme.logCommand
        } else {
            Theme.logText
        }
    }
}
