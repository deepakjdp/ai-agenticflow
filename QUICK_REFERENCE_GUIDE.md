# Quick Reference Guide: Struts to Spring Boot Migration

This guide provides quick reference examples for common migration patterns.

---

## Table of Contents
1. [Struts Action → Spring Controller](#struts-action--spring-controller)
2. [ActionForm → DTO](#actionform--dto)
3. [DAO → Repository](#dao--repository)
4. [JSP → Thymeleaf](#jsp--thymeleaf)
5. [Validation](#validation)
6. [Exception Handling](#exception-handling)
7. [Configuration](#configuration)
8. [Database Queries](#database-queries)

---

## Struts Action → Spring Controller

### Before (Struts)
```java
// struts-config.xml
<action path="/employee/save"
        type="com.company.action.EmployeeAction"
        name="employeeForm"
        scope="request"
        validate="true">
    <forward name="success" path="/WEB-INF/jsp/employee/success.jsp"/>
    <forward name="error" path="/WEB-INF/jsp/employee/form.jsp"/>
</action>

// EmployeeAction.java
public class EmployeeAction extends Action {
    public ActionForward execute(ActionMapping mapping,
                                ActionForm form,
                                HttpServletRequest request,
                                HttpServletResponse response) 
            throws Exception {
        
        EmployeeForm empForm = (EmployeeForm) form;
        
        // Validation
        ActionErrors errors = new ActionErrors();
        if (empForm.getFirstName() == null || empForm.getFirstName().isEmpty()) {
            errors.add("firstName", new ActionMessage("error.firstName.required"));
        }
        
        if (!errors.isEmpty()) {
            saveErrors(request, errors);
            return mapping.findForward("error");
        }
        
        // Business logic (should be in service layer)
        EmployeeDAO dao = new EmployeeDAO();
        Employee emp = new Employee();
        emp.setFirstName(empForm.getFirstName());
        emp.setLastName(empForm.getLastName());
        emp.setSalary(empForm.getSalary());
        
        dao.save(emp);
        
        request.setAttribute("message", "Employee saved successfully");
        return mapping.findForward("success");
    }
}
```

### After (Spring Boot)
```java
// EmployeeController.java
@RestController
@RequestMapping("/api/employees")
@Validated
public class EmployeeController {
    
    private final EmployeeService employeeService;
    
    @Autowired
    public EmployeeController(EmployeeService employeeService) {
        this.employeeService = employeeService;
    }
    
    @PostMapping
    public ResponseEntity<EmployeeDTO> createEmployee(
            @Valid @RequestBody EmployeeDTO employeeDTO) {
        EmployeeDTO created = employeeService.create(employeeDTO);
        return ResponseEntity
            .status(HttpStatus.CREATED)
            .body(created);
    }
    
    @GetMapping("/{id}")
    public ResponseEntity<EmployeeDTO> getEmployee(@PathVariable Long id) {
        EmployeeDTO employee = employeeService.findById(id);
        return ResponseEntity.ok(employee);
    }
    
    @PutMapping("/{id}")
    public ResponseEntity<EmployeeDTO> updateEmployee(
            @PathVariable Long id,
            @Valid @RequestBody EmployeeDTO employeeDTO) {
        EmployeeDTO updated = employeeService.update(id, employeeDTO);
        return ResponseEntity.ok(updated);
    }
    
    @DeleteMapping("/{id}")
    public ResponseEntity<Void> deleteEmployee(@PathVariable Long id) {
        employeeService.delete(id);
        return ResponseEntity.noContent().build();
    }
    
    @GetMapping
    public ResponseEntity<Page<EmployeeDTO>> getAllEmployees(
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "10") int size,
            @RequestParam(defaultValue = "id") String sortBy) {
        Pageable pageable = PageRequest.of(page, size, Sort.by(sortBy));
        Page<EmployeeDTO> employees = employeeService.findAll(pageable);
        return ResponseEntity.ok(employees);
    }
}

// For traditional MVC (not REST)
@Controller
@RequestMapping("/employees")
public class EmployeeViewController {
    
    private final EmployeeService employeeService;
    
    @Autowired
    public EmployeeViewController(EmployeeService employeeService) {
        this.employeeService = employeeService;
    }
    
    @GetMapping("/new")
    public String showForm(Model model) {
        model.addAttribute("employee", new EmployeeDTO());
        return "employee/form";
    }
    
    @PostMapping
    public String saveEmployee(@Valid @ModelAttribute("employee") EmployeeDTO employeeDTO,
                              BindingResult result,
                              RedirectAttributes redirectAttributes) {
        if (result.hasErrors()) {
            return "employee/form";
        }
        
        employeeService.create(employeeDTO);
        redirectAttributes.addFlashAttribute("message", "Employee saved successfully");
        return "redirect:/employees";
    }
}
```

---

## ActionForm → DTO

### Before (Struts)
```java
// EmployeeForm.java
public class EmployeeForm extends ActionForm {
    private String id;
    private String firstName;
    private String lastName;
    private String salary;
    
    @Override
    public ActionErrors validate(ActionMapping mapping, 
                                HttpServletRequest request) {
        ActionErrors errors = new ActionErrors();
        
        if (firstName == null || firstName.trim().isEmpty()) {
            errors.add("firstName", 
                new ActionMessage("error.firstName.required"));
        }
        
        if (lastName == null || lastName.trim().isEmpty()) {
            errors.add("lastName", 
                new ActionMessage("error.lastName.required"));
        }
        
        return errors;
    }
    
    // Getters and setters
}
```

### After (Spring Boot)
```java
// EmployeeDTO.java
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class EmployeeDTO {
    
    private Long id;
    
    @NotBlank(message = "First name is required")
    @Size(min = 2, max = 50, message = "First name must be between 2 and 50 characters")
    private String firstName;
    
    @NotBlank(message = "Last name is required")
    @Size(min = 2, max = 50, message = "Last name must be between 2 and 50 characters")
    private String lastName;
    
    @Email(message = "Invalid email format")
    private String email;
    
    @NotNull(message = "Hire date is required")
    @PastOrPresent(message = "Hire date cannot be in the future")
    private LocalDate hireDate;
    
    @NotNull(message = "Salary is required")
    @DecimalMin(value = "0.0", inclusive = false, message = "Salary must be greater than 0")
    @Digits(integer = 10, fraction = 2, message = "Invalid salary format")
    private BigDecimal salary;
    
    private Long departmentId;
    private String departmentName;
}
```

---

## DAO → Repository

### Before (Struts/JDBC)
```java
// EmployeeDAO.java
public class EmployeeDAO {
    
    public Employee findById(Long id) throws SQLException {
        Connection conn = null;
        PreparedStatement stmt = null;
        ResultSet rs = null;
        
        try {
            conn = getConnection();
            stmt = conn.prepareStatement(
                "SELECT * FROM EMPLOYEE WHERE EMP_ID = ?");
            stmt.setLong(1, id);
            rs = stmt.executeQuery();
            
            if (rs.next()) {
                Employee emp = new Employee();
                emp.setId(rs.getLong("EMP_ID"));
                emp.setFirstName(rs.getString("FIRST_NAME"));
                emp.setLastName(rs.getString("LAST_NAME"));
                emp.setSalary(rs.getBigDecimal("SALARY"));
                return emp;
            }
            return null;
        } finally {
            closeResources(rs, stmt, conn);
        }
    }
    
    public void save(Employee employee) throws SQLException {
        Connection conn = null;
        PreparedStatement stmt = null;
        
        try {
            conn = getConnection();
            stmt = conn.prepareStatement(
                "INSERT INTO EMPLOYEE (FIRST_NAME, LAST_NAME, SALARY) VALUES (?, ?, ?)");
            stmt.setString(1, employee.getFirstName());
            stmt.setString(2, employee.getLastName());
            stmt.setBigDecimal(3, employee.getSalary());
            stmt.executeUpdate();
        } finally {
            closeResources(null, stmt, conn);
        }
    }
    
    public List<Employee> findAll() throws SQLException {
        // Similar pattern...
    }
}
```

### After (Spring Data JPA)
```java
// EmployeeRepository.java
@Repository
public interface EmployeeRepository extends JpaRepository<Employee, Long> {
    
    // Method name query
    List<Employee> findByLastName(String lastName);
    
    List<Employee> findByFirstNameContainingIgnoreCase(String firstName);
    
    // JPQL query
    @Query("SELECT e FROM Employee e WHERE e.salary > :minSalary")
    List<Employee> findHighEarners(@Param("minSalary") BigDecimal minSalary);
    
    @Query("SELECT e FROM Employee e WHERE e.department.id = :deptId")
    List<Employee> findByDepartmentId(@Param("deptId") Long deptId);
    
    // Native query
    @Query(value = "SELECT * FROM employee WHERE hire_date > :date", 
           nativeQuery = true)
    List<Employee> findRecentHires(@Param("date") LocalDate date);
    
    // Custom query with pagination
    @Query("SELECT e FROM Employee e WHERE e.lastName LIKE %:search% OR e.firstName LIKE %:search%")
    Page<Employee> searchEmployees(@Param("search") String search, Pageable pageable);
    
    // Modifying query
    @Modifying
    @Query("UPDATE Employee e SET e.salary = e.salary * 1.1 WHERE e.department.id = :deptId")
    int giveRaiseToDepartment(@Param("deptId") Long deptId);
    
    // Check existence
    boolean existsByEmail(String email);
    
    // Count
    long countByDepartmentId(Long departmentId);
    
    // Delete
    void deleteByLastName(String lastName);
}

// Custom repository implementation (if needed)
public interface EmployeeRepositoryCustom {
    List<Employee> findByComplexCriteria(EmployeeSearchCriteria criteria);
}

@Repository
public class EmployeeRepositoryImpl implements EmployeeRepositoryCustom {
    
    @PersistenceContext
    private EntityManager entityManager;
    
    @Override
    public List<Employee> findByComplexCriteria(EmployeeSearchCriteria criteria) {
        CriteriaBuilder cb = entityManager.getCriteriaBuilder();
        CriteriaQuery<Employee> query = cb.createQuery(Employee.class);
        Root<Employee> employee = query.from(Employee.class);
        
        List<Predicate> predicates = new ArrayList<>();
        
        if (criteria.getFirstName() != null) {
            predicates.add(cb.like(employee.get("firstName"), 
                "%" + criteria.getFirstName() + "%"));
        }
        
        if (criteria.getMinSalary() != null) {
            predicates.add(cb.greaterThanOrEqualTo(
                employee.get("salary"), criteria.getMinSalary()));
        }
        
        query.where(predicates.toArray(new Predicate[0]));
        
        return entityManager.createQuery(query).getResultList();
    }
}
```

---

## JSP → Thymeleaf

### Before (JSP)
```jsp
<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ taglib uri="http://struts.apache.org/tags-html" prefix="html" %>
<%@ taglib uri="http://struts.apache.org/tags-bean" prefix="bean" %>
<%@ taglib uri="http://java.sun.com/jsp/jstl/core" prefix="c" %>

<!DOCTYPE html>
<html>
<head>
    <title><bean:message key="employee.form.title"/></title>
</head>
<body>
    <h1><bean:message key="employee.form.header"/></h1>
    
    <html:errors/>
    
    <html:form action="/employee/save">
        <table>
            <tr>
                <td><bean:message key="employee.firstName"/>:</td>
                <td><html:text property="firstName" size="30"/></td>
            </tr>
            <tr>
                <td><bean:message key="employee.lastName"/>:</td>
                <td><html:text property="lastName" size="30"/></td>
            </tr>
            <tr>
                <td><bean:message key="employee.salary"/>:</td>
                <td><html:text property="salary" size="10"/></td>
            </tr>
            <tr>
                <td colspan="2">
                    <html:submit value="Save"/>
                    <html:cancel value="Cancel"/>
                </td>
            </tr>
        </table>
    </html:form>
    
    <h2>Employee List</h2>
    <table border="1">
        <tr>
            <th>ID</th>
            <th>First Name</th>
            <th>Last Name</th>
            <th>Salary</th>
            <th>Actions</th>
        </tr>
        <c:forEach var="emp" items="${employees}">
            <tr>
                <td>${emp.id}</td>
                <td>${emp.firstName}</td>
                <td>${emp.lastName}</td>
                <td>${emp.salary}</td>
                <td>
                    <a href="<c:url value='/employee/edit?id=${emp.id}'/>">Edit</a>
                    <a href="<c:url value='/employee/delete?id=${emp.id}'/>">Delete</a>
                </td>
            </tr>
        </c:forEach>
    </table>
</body>
</html>
```

### After (Thymeleaf)
```html
<!DOCTYPE html>
<html xmlns:th="http://www.thymeleaf.org">
<head>
    <title th:text="#{employee.form.title}">Employee Form</title>
    <link rel="stylesheet" th:href="@{/css/style.css}">
</head>
<body>
    <h1 th:text="#{employee.form.header}">Employee Form</h1>
    
    <!-- Display validation errors -->
    <div th:if="${#fields.hasErrors('*')}" class="alert alert-danger">
        <ul>
            <li th:each="err : ${#fields.errors('*')}" th:text="${err}"></li>
        </ul>
    </div>
    
    <!-- Display success message -->
    <div th:if="${message}" class="alert alert-success" th:text="${message}"></div>
    
    <form th:action="@{/employees}" th:object="${employee}" method="post">
        <input type="hidden" th:field="*{id}">
        
        <table>
            <tr>
                <td><label th:text="#{employee.firstName}">First Name:</label></td>
                <td>
                    <input type="text" th:field="*{firstName}" size="30">
                    <span th:if="${#fields.hasErrors('firstName')}" 
                          th:errors="*{firstName}" 
                          class="error"></span>
                </td>
            </tr>
            <tr>
                <td><label th:text="#{employee.lastName}">Last Name:</label></td>
                <td>
                    <input type="text" th:field="*{lastName}" size="30">
                    <span th:if="${#fields.hasErrors('lastName')}" 
                          th:errors="*{lastName}" 
                          class="error"></span>
                </td>
            </tr>
            <tr>
                <td><label th:text="#{employee.salary}">Salary:</label></td>
                <td>
                    <input type="number" th:field="*{salary}" step="0.01">
                    <span th:if="${#fields.hasErrors('salary')}" 
                          th:errors="*{salary}" 
                          class="error"></span>
                </td>
            </tr>
            <tr>
                <td colspan="2">
                    <button type="submit">Save</button>
                    <a th:href="@{/employees}" class="btn">Cancel</a>
                </td>
            </tr>
        </table>
    </form>
    
    <h2>Employee List</h2>
    <table border="1">
        <thead>
            <tr>
                <th>ID</th>
                <th>First Name</th>
                <th>Last Name</th>
                <th>Salary</th>
                <th>Actions</th>
            </tr>
        </thead>
        <tbody>
            <tr th:each="emp : ${employees}">
                <td th:text="${emp.id}">1</td>
                <td th:text="${emp.firstName}">John</td>
                <td th:text="${emp.lastName}">Doe</td>
                <td th:text="${#numbers.formatDecimal(emp.salary, 1, 2)}">50000.00</td>
                <td>
                    <a th:href="@{/employees/{id}/edit(id=${emp.id})}">Edit</a>
                    <form th:action="@{/employees/{id}(id=${emp.id})}" 
                          method="post" style="display:inline;">
                        <input type="hidden" name="_method" value="delete">
                        <button type="submit" onclick="return confirm('Are you sure?')">
                            Delete
                        </button>
                    </form>
                </td>
            </tr>
            <tr th:if="${#lists.isEmpty(employees)}">
                <td colspan="5">No employees found</td>
            </tr>
        </tbody>
    </table>
    
    <!-- Pagination -->
    <div th:if="${employees.totalPages > 1}">
        <ul class="pagination">
            <li th:class="${employees.first} ? 'disabled'">
                <a th:href="@{/employees(page=${employees.number - 1})}">Previous</a>
            </li>
            <li th:each="i : ${#numbers.sequence(0, employees.totalPages - 1)}"
                th:class="${i == employees.number} ? 'active'">
                <a th:href="@{/employees(page=${i})}" th:text="${i + 1}">1</a>
            </li>
            <li th:class="${employees.last} ? 'disabled'">
                <a th:href="@{/employees(page=${employees.number + 1})}">Next</a>
            </li>
        </ul>
    </div>
</body>
</html>
```

---

## Validation

### Before (Struts validation.xml)
```xml
<form-validation>
    <formset>
        <form name="employeeForm">
            <field property="firstName" depends="required,minlength,maxlength">
                <arg key="employee.firstName"/>
                <arg name="minlength" key="${var:minlength}" resource="false"/>
                <arg name="maxlength" key="${var:maxlength}" resource="false"/>
                <var>
                    <var-name>minlength</var-name>
                    <var-value>2</var-value>
                </var>
                <var>
                    <var-name>maxlength</var-name>
                    <var-value>50</var-value>
                </var>
            </field>
            <field property="email" depends="required,email">
                <arg key="employee.email"/>
            </field>
        </form>
    </formset>
</form-validation>
```

### After (Bean Validation)
```java
@Data
public class EmployeeDTO {
    
    @NotBlank(message = "First name is required")
    @Size(min = 2, max = 50, message = "First name must be between {min} and {max} characters")
    private String firstName;
    
    @NotBlank(message = "Last name is required")
    @Size(min = 2, max = 50)
    private String lastName;
    
    @NotBlank(message = "Email is required")
    @Email(message = "Invalid email format")
    private String email;
    
    @NotNull(message = "Hire date is required")
    @PastOrPresent(message = "Hire date cannot be in the future")
    private LocalDate hireDate;
    
    @NotNull(message = "Salary is required")
    @DecimalMin(value = "0.0", inclusive = false, message = "Salary must be greater than 0")
    @DecimalMax(value = "1000000.0", message = "Salary cannot exceed 1,000,000")
    private BigDecimal salary;
    
    @Pattern(regexp = "^\\d{3}-\\d{2}-\\d{4}$", message = "SSN must be in format XXX-XX-XXXX")
    private String ssn;
    
    // Custom validation
    @ValidPhoneNumber
    private String phoneNumber;
}

// Custom validator
@Target({ElementType.FIELD})
@Retention(RetentionPolicy.RUNTIME)
@Constraint(validatedBy = PhoneNumberValidator.class)
public @interface ValidPhoneNumber {
    String message() default "Invalid phone number";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}

public class PhoneNumberValidator implements ConstraintValidator<ValidPhoneNumber, String> {
    
    @Override
    public boolean isValid(String phoneNumber, ConstraintValidatorContext context) {
        if (phoneNumber == null) {
            return true; // Use @NotNull for null check
        }
        return phoneNumber.matches("^\\+?[1-9]\\d{1,14}$");
    }
}
```

---

## Exception Handling

### Before (Struts)
```java
public class EmployeeAction extends Action {
    public ActionForward execute(...) throws Exception {
        try {
            // Business logic
        } catch (SQLException e) {
            ActionErrors errors = new ActionErrors();
            errors.add(ActionErrors.GLOBAL_MESSAGE, 
                new ActionMessage("error.database"));
            saveErrors(request, errors);
            return mapping.findForward("error");
        }
    }
}
```

### After (Spring Boot)
```java
// Global exception handler
@RestControllerAdvice
public class GlobalExceptionHandler {
    
    @ExceptionHandler(ResourceNotFoundException.class)
    public ResponseEntity<ErrorResponse> handleResourceNotFound(
            ResourceNotFoundException ex, WebRequest request) {
        ErrorResponse error = ErrorResponse.builder()
            .timestamp(LocalDateTime.now())
            .status(HttpStatus.NOT_FOUND.value())
            .error("Not Found")
            .message(ex.getMessage())
            .path(request.getDescription(false))
            .build();
        return new ResponseEntity<>(error, HttpStatus.NOT_FOUND);
    }
    
    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ErrorResponse> handleValidationException(
            MethodArgumentNotValidException ex) {
        Map<String, String> errors = new HashMap<>();
        ex.getBindingResult().getFieldErrors().forEach(error ->
            errors.put(error.getField(), error.getDefaultMessage())
        );
        
        ErrorResponse error = ErrorResponse.builder()
            .timestamp(LocalDateTime.now())
            .status(HttpStatus.BAD_REQUEST.value())
            .error("Validation Failed")
            .message("Invalid input")
            .validationErrors(errors)
            .build();
        return new ResponseEntity<>(error, HttpStatus.BAD_REQUEST);
    }
    
    @ExceptionHandler(DataIntegrityViolationException.class)
    public ResponseEntity<ErrorResponse> handleDataIntegrityViolation(
            DataIntegrityViolationException ex) {
        ErrorResponse error = ErrorResponse.builder()
            .timestamp(LocalDateTime.now())
            .status(HttpStatus.CONFLICT.value())
            .error("Data Integrity Violation")
            .message("Database constraint violation")
            .build();
        return new ResponseEntity<>(error, HttpStatus.CONFLICT);
    }
    
    @ExceptionHandler(Exception.class)
    public ResponseEntity<ErrorResponse> handleGlobalException(
            Exception ex, WebRequest request) {
        ErrorResponse error = ErrorResponse.builder()
            .timestamp(LocalDateTime.now())
            .status(HttpStatus.INTERNAL_SERVER_ERROR.value())
            .error("Internal Server Error")
            .message("An unexpected error occurred")
            .path(request.getDescription(false))
            .build();
        return new ResponseEntity<>(error, HttpStatus.INTERNAL_SERVER_ERROR);
    }
}

@Data
@Builder
public class ErrorResponse {
    private LocalDateTime timestamp;
    private int status;
    private String error;
    private String message;
    private String path;
    private Map<String, String> validationErrors;
}

// Custom exceptions
public class ResourceNotFoundException extends RuntimeException {
    public ResourceNotFoundException(String message) {
        super(message);
    }
}

public class BusinessException extends RuntimeException {
    public BusinessException(String message) {
        super(message);
    }
}
```

---

## Configuration

### Before (Struts)
```xml
<!-- struts-config.xml -->
<struts-config>
    <data-sources>
        <data-source type="org.apache.commons.dbcp.BasicDataSource">
            <set-property property="driverClassName" value="com.ibm.db2.jcc.DB2Driver"/>
            <set-property property="url" value="jdbc:db2://localhost:50000/APPDB"/>
            <set-property property="username" value="db2user"/>
            <set-property property="password" value="password"/>
        </data-source>
    </data-sources>
    
    <form-beans>
        <form-bean name="employeeForm" type="com.company.form.EmployeeForm"/>
    </form-beans>
    
    <action-mappings>
        <action path="/employee/list" type="com.company.action.EmployeeListAction">
            <forward name="success" path="/WEB-INF/jsp/employee/list.jsp"/>
        </action>
    </action-mappings>
    
    <message-resources parameter="ApplicationResources"/>
</struts-config>
```

### After (Spring Boot)
```yaml
# application.yml
spring:
  application:
    name: modernized-app
  
  datasource:
    url: jdbc:postgresql://localhost:5432/appdb
    username: ${DB_USERNAME:postgres}
    password: ${DB_PASSWORD:password}
    driver-class-name: org.postgresql.Driver
    hikari:
      maximum-pool-size: 10
      minimum-idle: 5
      connection-timeout: 30000
      idle-timeout: 600000
      max-lifetime: 1800000
  
  jpa:
    hibernate:
      ddl-auto: validate
    properties:
      hibernate:
        dialect: org.hibernate.dialect.PostgreSQLDialect
        format_sql: true
        use_sql_comments: true
        jdbc:
          batch_size: 20
        order_inserts: true
        order_updates: true
    show-sql: false
    open-in-view: false
  
  flyway:
    enabled: true
    locations: classpath:db/migration
    baseline-on-migrate: true
  
  messages:
    basename: messages
    encoding: UTF-8
  
  thymeleaf:
    cache: false
    prefix: classpath:/templates/
    suffix: .html
  
  security:
    user:
      name: admin
      password: ${ADMIN_PASSWORD:admin}

server:
  port: 8080
  servlet:
    context-path: /
    session:
      timeout: 30m
  compression:
    enabled: true
    mime-types: text/html,text/xml,text/plain,text/css,application/javascript,application/json

logging:
  level:
    root: INFO
    com.company.app: DEBUG
    org.hibernate.SQL: DEBUG
    org.hibernate.type.descriptor.sql.BasicBinder: TRACE
  pattern:
    console: "%d{yyyy-MM-dd HH:mm:ss} - %msg%n"
    file: "%d{yyyy-MM-dd HH:mm:ss} [%thread] %-5level %logger{36} - %msg%n"
  file:
    name: logs/application.log
    max-size: 10MB
    max-history: 30

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      show-details: when-authorized
  metrics:
    export:
      prometheus:
        enabled: true
```

```java
// Java Configuration
@Configuration
public class AppConfig {
    
    @Bean
    public ModelMapper modelMapper() {
        return new ModelMapper();
    }
    
    @Bean
    public ObjectMapper objectMapper() {
        ObjectMapper mapper = new ObjectMapper();
        mapper.registerModule(new JavaTimeModule());
        mapper.disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
        return mapper;
    }
    
    @Bean
    public RestTemplate restTemplate(RestTemplateBuilder builder) {
        return builder
            .setConnectTimeout(Duration.ofSeconds(10))
            .setReadTimeout(Duration.ofSeconds(10))
            .build();
    }
}
```

---

## Database Queries

### DB2 to PostgreSQL SQL Differences

```sql
-- Sequence/Identity
-- DB2
CREATE TABLE employee (
    emp_id INTEGER NOT NULL GENERATED ALWAYS AS IDENTITY,
    ...
);

-- PostgreSQL
CREATE TABLE employee (
    emp_id SERIAL PRIMARY KEY,
    ...
);
-- Or
CREATE SEQUENCE employee_seq;
CREATE TABLE employee (
    emp_id INTEGER DEFAULT nextval('employee_seq') PRIMARY KEY,
    ...
);

-- String concatenation
-- DB2
SELECT first_name || ' ' || last_name AS full_name FROM employee;

-- PostgreSQL (same)
SELECT first_name || ' ' || last_name AS full_name FROM employee;
-- Or
SELECT CONCAT(first_name, ' ', last_name) AS full_name FROM employee;

-- Date functions
-- DB2
SELECT CURRENT DATE, CURRENT TIME, CURRENT TIMESTAMP FROM SYSIBM.SYSDUMMY1;

-- PostgreSQL
SELECT CURRENT_DATE, CURRENT_TIME, CURRENT_TIMESTAMP;

-- Substring
-- DB2
SELECT SUBSTR(first_name, 1, 3) FROM employee;

-- PostgreSQL
SELECT SUBSTRING(first_name FROM 1 FOR 3) FROM employee;
-- Or
SELECT SUBSTR(first_name, 1, 3) FROM employee;

-- Limit/Offset
-- DB2
SELECT * FROM employee FETCH FIRST 10 ROWS ONLY;

-- PostgreSQL
SELECT * FROM employee LIMIT 10;
SELECT * FROM employee LIMIT 10 OFFSET 20;

-- Coalesce (same in both)
SELECT COALESCE(middle_name, '') FROM employee;

-- Case statement (same in both)
SELECT 
    CASE 
        WHEN salary > 100000 THEN 'High'
        WHEN salary > 50000 THEN 'Medium'
        ELSE 'Low'
    END AS salary_range
FROM employee;
```

---

## Quick Tips

### 1. Dependency Injection
```java
// Bad (Field injection)
@Autowired
private EmployeeService employeeService;

// Good (Constructor injection)
private final EmployeeService employeeService;

@Autowired
public EmployeeController(EmployeeService employeeService) {
    this.employeeService = employeeService;
}
```

### 2. Transaction Management
```java
@Service
@Transactional // Class-level for all methods
public class EmployeeService {
    
    @Transactional(readOnly = true) // Read-only for queries
    public EmployeeDTO findById(Long id) {
        // ...
    }
    
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void createAuditLog(AuditLog log) {
        // Runs in separate transaction
    }
}
```

### 3. Logging
```java
@Slf4j // Lombok annotation
@Service
public class EmployeeService {
    
    public EmployeeDTO create(EmployeeDTO dto) {
        log.debug("Creating employee: {}", dto);
        try {
            // Business logic
            log.info("Employee created successfully: {}", dto.getId());
        } catch (Exception e) {
            log.error("Error creating employee", e);
            throw e;
        }
    }
}
```

### 4. Testing
```java
@SpringBootTest
@AutoConfigureMockMvc
class EmployeeControllerTest {
    
    @Autowired
    private MockMvc mockMvc;
    
    @MockBean
    private EmployeeService employeeService;
    
    @Test
    void testGetEmployee() throws Exception {
        EmployeeDTO dto = new EmployeeDTO();
        dto.setId(1L);
        dto.setFirstName("John");
        
        when(employeeService.findById(1L)).thenReturn(dto);
        
        mockMvc.perform(get("/api/employees/1"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(1))
            .andExpect(jsonPath("$.firstName").value("John"));
    }
}
```

---

## Common Pitfalls

1. **N+1 Query Problem**: Use `@EntityGraph` or JOIN FETCH
2. **Open Session in View**: Disable it (`spring.jpa.open-in-view=false`)
3. **Lazy Loading**: Handle `LazyInitializationException` properly
4. **Transaction Boundaries**: Don't call transactional methods from same class
5. **DTO Mapping**: Don't expose entities directly in REST APIs

---

This quick reference should help you migrate common patterns from Struts to Spring Boot efficiently!