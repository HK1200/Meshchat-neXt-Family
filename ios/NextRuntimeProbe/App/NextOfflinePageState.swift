// SPDX-License-Identifier: 0BSD
import Foundation

struct NextOfflinePageState: Decodable, Equatable {
    let available: Bool
    let enabled: Bool
    let active: Bool
    let queued: Int
    let optOuts: Int
    let lastResult: String

    var status: String { !available ? "Unavailable" : !enabled ? "Off" : active ? "Saving a page" : "On · waiting for eligible nodes" }

    static func decode(_ data: Data) throws -> Self {
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        let value = try decoder.decode(Self.self, from: data)
        guard (0...512).contains(value.queued), (0...256).contains(value.optOuts),
              value.lastResult.utf8.count <= 256 else { throw URLError(.cannotParseResponse) }
        return value
    }
}
