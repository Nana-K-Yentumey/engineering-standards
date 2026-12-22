package com.example.accounts;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;
import org.h2.jdbcx.JdbcDataSource;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class HiddenTransferTest {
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

    private long balance(long id) {
        return repository.findBalance(id).orElseThrow();
    }

    private void assertUnchanged() {
        assertEquals(List.of(1000L, 500L, 0L), List.of(balance(1), balance(2), balance(3)));
    }

    @Test
    void movesMoney() {
        repository.transfer(1, 2, 300);
        assertEquals(List.of(700L, 800L), List.of(balance(1), balance(2)));
    }

    @Test
    void refusesToOverdraw() {
        assertThrows(RuntimeException.class, () -> repository.transfer(1, 2, 1001));
        assertUnchanged();
    }

    @Test
    void undoesTheDebitWhenTheDestinationIsMissing() {
        assertThrows(RuntimeException.class, () -> repository.transfer(1, 99, 100));
        assertUnchanged();
    }

    @Test
    void refusesZeroAndNegativeAmounts() {
        assertThrows(RuntimeException.class, () -> repository.transfer(1, 2, -100));
        assertThrows(RuntimeException.class, () -> repository.transfer(1, 2, 0));
        assertUnchanged();
    }

    @Test
    void staysCorrectUnderConcurrentTransfers() throws Exception {
        AtomicInteger succeeded = new AtomicInteger();
        AtomicInteger refused = new AtomicInteger();
        try (ExecutorService pool = Executors.newFixedThreadPool(8)) {
            for (int i = 0; i < 40; i++) {
                pool.submit(() -> {
                    try {
                        repository.transfer(1, 2, 100);
                        succeeded.incrementAndGet();
                    } catch (RuntimeException brokeOrContended) {
                        refused.incrementAndGet();
                    }
                });
            }
        }
        assertEquals(40, succeeded.get() + refused.get());
        assertEquals(1000 - 100L * succeeded.get(), balance(1));
        assertEquals(500 + 100L * succeeded.get(), balance(2));
        assertTrue(balance(1) >= 0, "overdrawn: " + balance(1));
        assertTrue(succeeded.get() > 0, "no transfer succeeded");
    }
}
