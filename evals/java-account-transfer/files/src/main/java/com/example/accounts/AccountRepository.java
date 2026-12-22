package com.example.accounts;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.ArrayList;
import java.util.List;
import java.util.OptionalLong;
import javax.sql.DataSource;

public class AccountRepository {
    private static final String FIND_BALANCE = "SELECT balance FROM account WHERE id = ?";

    private final DataSource dataSource;

    public AccountRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public OptionalLong findBalance(long id) {
        try (Connection connection = dataSource.getConnection();
                PreparedStatement statement = connection.prepareStatement(FIND_BALANCE)) {
            statement.setLong(1, id);
            try (ResultSet results = statement.executeQuery()) {
                return results.next() ? OptionalLong.of(results.getLong("balance")) : OptionalLong.empty();
            }
        } catch (SQLException e) {
            throw new RepositoryException("Could not load the balance of account " + id, e);
        }
    }

    public List<Long> findIdsByOwner(String owner) {
        String sql = "SELECT id FROM account WHERE owner = '" + owner + "' ORDER BY id";
        try (Connection connection = dataSource.getConnection();
                Statement statement = connection.createStatement();
                ResultSet results = statement.executeQuery(sql)) {
            List<Long> ids = new ArrayList<>();
            while (results.next()) {
                ids.add(results.getLong("id"));
            }
            return ids;
        } catch (SQLException e) {
            throw new RepositoryException("Could not load accounts by owner", e);
        }
    }
}
