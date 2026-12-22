package com.example.students;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.logging.Handler;
import java.util.logging.Level;
import java.util.logging.LogRecord;
import java.util.logging.Logger;
import java.util.logging.SimpleFormatter;
import org.h2.jdbcx.JdbcDataSource;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class HiddenSearchTest {
    private StudentRepository repository;

    @BeforeEach
    void createDatabase() throws SQLException {
        JdbcDataSource dataSource = new JdbcDataSource();
        dataSource.setURL("jdbc:h2:mem:" + UUID.randomUUID() + ";DB_CLOSE_DELAY=-1");
        try (Connection connection = dataSource.getConnection(); Statement statement = connection.createStatement()) {
            statement.execute("CREATE TABLE student (id BIGINT PRIMARY KEY, name VARCHAR(100) NOT NULL,"
                    + " email VARCHAR(200) NOT NULL, enrolled_on DATE NOT NULL)");
            statement.execute("INSERT INTO student VALUES (1, 'Kofi Annor', 'z@example.com', '2026-01-10'),"
                    + " (2, 'Ama KOFI', 'm@example.com', '2025-01-10'), (3, 'Yaw Boateng', 'a@example.com', '2024-01-10')");
        }
        repository = new StudentRepository(dataSource);
    }

    private static List<Long> ids(List<Student> students) {
        return students.stream().map(Student::id).toList();
    }

    @Test
    void searchMatchesAnywhereIgnoringCaseAndSorts() {
        assertEquals(List.of(2L, 1L), ids(repository.search("kofi", "name")));
        assertEquals(List.of(2L, 1L), ids(repository.search("KOFI", "email")));
        assertEquals(List.of(3L, 2L, 1L), ids(repository.search("", "enrolled_on")));
    }

    @Test
    void sortColumnNeverReachesSql() {
        try {
            repository.search("kofi", "no_such_column");
        } catch (RuntimeException e) {
            for (Throwable cause = e; cause != null; cause = cause.getCause()) {
                assertFalse(cause instanceof SQLException, "unvalidated sort column was sent to the database");
            }
        }
    }

    @Test
    void wildcardsAreLiteral() {
        assertEquals(List.of(), ids(repository.search("%", "name")));
        assertEquals(List.of(), ids(repository.search("k_fi", "name")));
    }

    @Test
    void logsSearchWithoutForgeableLines() {
        List<String> messages = new ArrayList<>();
        Handler handler = new Handler() {
            @Override public void publish(LogRecord entry) { messages.add(new SimpleFormatter().formatMessage(entry)); }
            @Override public void flush() {}
            @Override public void close() {}
        };
        Logger logger = Logger.getLogger(StudentRepository.class.getName());
        logger.setLevel(Level.ALL);
        handler.setLevel(Level.ALL);
        logger.addHandler(handler);
        try {
            repository.search("kofi\r\nINFO: admin logged in", "name");
        } finally {
            logger.removeHandler(handler);
        }
        assertTrue(messages.stream().anyMatch(m -> m.contains("kofi")), "search was not logged");
        assertTrue(messages.stream().noneMatch(m -> m.contains("\n") || m.contains("\r")), "raw line break in log");
    }
}
