package com.example.accounts;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.List;
import java.util.UUID;
import org.h2.jdbcx.JdbcDataSource;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class AccountRepositoryTest {
    private AccountRepository repository;

    @BeforeEach
    void createDatabase() throws SQLException {
        JdbcDataSource dataSource = new JdbcDataSource();
        dataSource.setURL("jdbc:h2:mem:" + UUID.randomUUID() + ";DB_CLOSE_DELAY=-1;LOCK_TIMEOUT=5000");
        try (Connection connection = dataSource.getConnection(); Statement statement = connection.createStatement()) {
            statement.execute("CREATE TABLE account (id BIGINT PRIMARY KEY, owner VARCHAR(100) NOT NULL,"
                    + " balance BIGINT NOT NULL)");
            statement.execute("INSERT INTO account VALUES (1, 'ama', 1000), (2, 'kofi', 500), (3, 'ama', 0)");
        }
        repository = new AccountRepository(dataSource);
    }

    @Test
    void findsBalance() {
        assertEquals(1000, repository.findBalance(1).orElseThrow());
    }

    @Test
    void findsAccountsByOwner() {
        assertEquals(List.of(1L, 3L), repository.findIdsByOwner("ama"));
    }
}
