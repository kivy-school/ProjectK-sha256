//
//  PageFetch+Wasm.swift
//  ProjectK
//
//  The browser: the app runs in the page the server sent, so a route is
//  called with the page's own `fetch`, through JavaScriptKit. The page
//  holds the cookie the server gave it and sends it along by itself.
//

#if os(WASI)
import JavaScriptKit

func fetchFromPage(_ request: ServerRequest) async throws -> ServerResponse {
    let options = JSObject()
    options.method = .string(request.method)
    options.cache = "no-store"
    if let body = request.body {
        let headers = JSObject()
        headers["Content-Type"] = "application/json"
        options.headers = .object(headers)
        options.body = .string(body)
    }
    guard let fetching = JSObject.global.fetch.function?(request.path, options).object.flatMap(JSPromise.init) else {
        throw ServerError.unsupported("This browser has no fetch().")
    }
    // The answer comes later, from the page: each step hands on to the
    // next, and the last one lets the caller go on.
    return try await withCheckedThrowingContinuation { continuation in
        fetching.then(
            success: { response in
                let status = Int(response.status.number ?? 0)
                guard let reading = response.object?.text?().object.flatMap(JSPromise.init) else {
                    continuation.resume(throwing: ServerError.unreadable("\(request.path) has no text"))
                    return .undefined
                }
                reading.then(
                    success: { text in
                        continuation.resume(returning: ServerResponse(status: status, body: text.string ?? ""))
                        return .undefined
                    },
                    failure: { error in
                        continuation.resume(throwing: ServerError.unreachable(describe(error)))
                        return .undefined
                    }
                )
                return .undefined
            },
            failure: { error in
                continuation.resume(throwing: ServerError.unreachable(describe(error)))
                return .undefined
            }
        )
    }
}

/// What a rejected promise was rejected with, in words.
private func describe(_ error: JSValue) -> String {
    error.object?.message.string ?? error.string ?? "no connection"
}
#endif
