//
//  Server.swift
//  ProjectK
//

import Foundation

/// The routes of the server the `projectk` command runs.
///
/// `send` is what carries a call: `Server.page` goes through the page the
/// app runs in; a test hands in answers of its own.
public struct Server: Sendable {
    public let send: @Sendable (ServerRequest) async throws -> ServerResponse

    public init(send: @escaping @Sendable (ServerRequest) async throws -> ServerResponse) {
        self.send = send
    }

    /// The server the page was loaded from.
    public static var page: Server { Server(send: fetchFromPage) }

    func get<Answer: Decodable>(_ path: String) async throws -> Answer {
        try await answer(to: ServerRequest(path: path))
    }

    func post<Order: Encodable, Answer: Decodable>(_ path: String, _ order: Order) async throws -> Answer {
        // The keys in one order: what is sent for an order is always the
        // same text.
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.sortedKeys]
        let body = String(decoding: try encoder.encode(order), as: UTF8.self)
        return try await answer(to: ServerRequest(method: "POST", path: path, body: body))
    }

    private func answer<Answer: Decodable>(to request: ServerRequest) async throws -> Answer {
        let response = try await send(request)
        let data = Data(response.body.utf8)
        guard (200..<300).contains(response.status) else {
            // A route says why in `error`.
            let said = try? JSONDecoder().decode(ServerFailure.self, from: data)
            throw ServerError.refused(said?.error ?? "The server answered \(response.status) to \(request.path).")
        }
        do {
            return try JSONDecoder().decode(Answer.self, from: data)
        } catch {
            throw ServerError.unreadable("\(request.path): \(error)")
        }
    }
}
